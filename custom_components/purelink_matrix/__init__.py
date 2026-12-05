"""The PureLink Matrix integration."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_USERNAME,
    Platform,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import format_mac
from pypurelinkmatrix import PureLinkClient

from .const import DOMAIN
from .coordinator import PureLinkCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.BUTTON, Platform.SELECT]

type PureLinkConfigEntry = ConfigEntry[PureLinkCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: PureLinkConfigEntry) -> bool:
    """Set up PureLink Matrix from a config entry."""
    host: str = entry.data[CONF_HOST]
    port: int = entry.data[CONF_PORT]

    client = PureLinkClient(
        websession=async_get_clientsession(hass),
        host=f"{host}:{port}" if port != 80 else host,  # noqa: PLR2004
        username=entry.data[CONF_USERNAME],
        password=entry.data[CONF_PASSWORD],
    )

    coordinator = PureLinkCoordinator(hass, entry, client, host, port)
    # The matrix is often switched off: setup does not fail in that case. The
    # entities stay unavailable and the coordinator picks the device up as soon
    # as it is powered on.
    await coordinator.async_refresh()
    entry.runtime_data = coordinator

    _async_migrate_unique_id(hass, entry, coordinator)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Entity names and the device MAC come from the device, but Home Assistant
    # stores them only when entities are added. Reload the entry when they change
    # (or are read for the first time) so the UI follows the device.
    known = _device_snapshot(coordinator)

    @callback
    def _async_check_device_changes() -> None:
        if not coordinator.last_update_success or coordinator.data is None:
            return
        if _device_snapshot(coordinator) != known:
            _LOGGER.debug("Port names or MAC changed on the device, reloading")
            hass.config_entries.async_schedule_reload(entry.entry_id)

    entry.async_on_unload(coordinator.async_add_listener(_async_check_device_changes))

    return True


async def async_unload_entry(hass: HomeAssistant, entry: PureLinkConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


def _device_snapshot(coordinator: PureLinkCoordinator) -> tuple[object, ...]:
    return (coordinator.port_names, coordinator.mac)


@callback
def _async_migrate_unique_id(
    hass: HomeAssistant, entry: PureLinkConfigEntry, coordinator: PureLinkCoordinator
) -> None:
    """Move entries created with a host:port unique ID to the device MAC."""
    if not (mac := coordinator.mac):
        return
    unique_id = format_mac(mac)
    if entry.unique_id == unique_id:
        return
    if hass.config_entries.async_entry_for_domain_unique_id(DOMAIN, unique_id):
        return
    _LOGGER.debug("Updating unique ID of %s to %s", entry.title, unique_id)
    hass.config_entries.async_update_entry(entry, unique_id=unique_id)
