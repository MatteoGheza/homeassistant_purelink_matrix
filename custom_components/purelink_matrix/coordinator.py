"""DataUpdateCoordinator for PureLink Matrix."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from pypurelinkmatrix import PureLinkClient
from pypurelinkmatrix.exceptions import PureLinkError

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL = timedelta(seconds=30)


class PureLinkCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator that polls the PureLink device for current state."""

    def __init__(self, hass: HomeAssistant, client: PureLinkClient) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.client = client

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch the latest state from the device.

        Returns a dict with keys:
            video_routing: {output_str: input_int}
            audio_state:   {output_str: {hdmi: bool, de_embed: bool}}
            edid_config:   {input_str: {type, index, name}}
            port_names:    {inputs: {...}, outputs: {...}, presets: {...}}
        """
        try:
            return await self.client.status.async_get_full_status()
        except PureLinkError as err:
            raise UpdateFailed(f"Error communicating with device: {err}") from err
        except Exception as err:
            raise UpdateFailed(f"Unexpected error: {err}") from err
