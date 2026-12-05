"""DataUpdateCoordinator for PureLink Matrix."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from datetime import timedelta
from typing import TYPE_CHECKING, Any, TypeVar

from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from pypurelinkmatrix.exceptions import AuthenticationError, PureLinkError

from .const import DOMAIN

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from homeassistant.core import HomeAssistant
    from pypurelinkmatrix import PureLinkClient

    from . import PureLinkConfigEntry

_LOGGER = logging.getLogger(__name__)

_T = TypeVar("_T")

# Polling while the device answers: one small HTTP request (delta CRC protocol).
ONLINE_INTERVAL = timedelta(seconds=30)
# While the device is off: only a TCP connect to the web port, no HTTP at all.
OFFLINE_INTERVAL = timedelta(seconds=60)

PROBE_TIMEOUT = 3  # seconds for the TCP reachability check
REQUEST_TIMEOUT = 15  # seconds for a whole status read (login + retry included)


class PureLinkCoordinator(DataUpdateCoordinator[dict[str, Any] | None]):
    """
    Poll the matrix, coping with a device that is usually switched off.

    While the device is unreachable the coordinator only probes its TCP port at a
    slow rate, so the network and the logs stay quiet. As soon as the port opens
    it logs in again and reads the full status. All device traffic goes through a
    lock, so the device never receives concurrent requests.
    """

    config_entry: PureLinkConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: PureLinkConfigEntry,
        client: PureLinkClient,
        host: str,
        port: int,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=DOMAIN,
            update_interval=OFFLINE_INTERVAL,
        )
        self.client = client
        self.host = host
        self.port = port
        self._online = False
        self._lock = asyncio.Lock()

    @property
    def port_names(self) -> dict[str, dict[str, str]]:
        """Return the port names, or an empty dict when unknown."""
        return (self.data or {}).get("port_names", {})

    @property
    def mac(self) -> str | None:
        """Return the device MAC address, once it has been read."""
        return (self.data or {}).get("network", {}).get("mac") or None

    async def _async_probe(self) -> bool:
        """Return True if the device's web port accepts a TCP connection."""
        try:
            async with asyncio.timeout(PROBE_TIMEOUT):
                _reader, writer = await asyncio.open_connection(self.host, self.port)
        except (OSError, TimeoutError):
            return False
        writer.close()
        with contextlib.suppress(OSError):
            await writer.wait_closed()
        return True

    def _set_offline(self) -> None:
        if self._online:
            _LOGGER.info("PureLink matrix %s is no longer reachable", self.host)
        self._online = False
        self.update_interval = OFFLINE_INTERVAL

    async def _async_update_data(self) -> dict[str, Any] | None:
        """Fetch the latest state from the device."""
        if not await self._async_probe():
            self._set_offline()
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="device_unreachable",
                translation_placeholders={"host": self.host},
            )

        async with self._lock:
            if not self._online:
                # The device was powered on (again): start a fresh session and
                # ask for every data block instead of trusting old CRCs.
                self.client.auth.is_authenticated = False
                self.client.status.data_crc = ["0", "0", "0", "0"]
            try:
                async with asyncio.timeout(REQUEST_TIMEOUT):
                    data = await self.client.status.async_get_full_status()
            except AuthenticationError as err:
                self._set_offline()
                raise ConfigEntryAuthFailed(
                    translation_domain=DOMAIN, translation_key="invalid_auth"
                ) from err
            except (PureLinkError, TimeoutError) as err:
                # Typically the web server is still booting after power on.
                self._set_offline()
                raise UpdateFailed(
                    translation_domain=DOMAIN,
                    translation_key="communication_error",
                    translation_placeholders={"error": str(err)},
                ) from err

        if not self._online:
            _LOGGER.info("PureLink matrix %s is online", self.host)
        self._online = True
        self.update_interval = ONLINE_INTERVAL
        return data

    async def async_send_command(self, command: Callable[[], Awaitable[_T]]) -> _T:
        """Run a device command serialized with polling, with a timeout."""
        async with self._lock:
            try:
                async with asyncio.timeout(REQUEST_TIMEOUT):
                    return await command()
            except (PureLinkError, TimeoutError) as err:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="command_failed",
                    translation_placeholders={"host": self.host, "error": str(err)},
                ) from err
