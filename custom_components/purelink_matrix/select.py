"""Select platform for PureLink Matrix — video routing."""

from __future__ import annotations

import asyncio
import logging

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import PureLinkCoordinator

_LOGGER = logging.getLogger(__name__)

NUM_OUTPUTS = 4
NUM_INPUTS = 4


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up PureLink Matrix select entities."""
    coordinator: PureLinkCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities: list[SelectEntity] = []

    # --- Video routing selects (one per output) ---
    for output in range(1, NUM_OUTPUTS + 1):
        entities.append(
            PureLinkOutputSourceSelect(
                coordinator,
                entry,
                output,
            )
        )

    async_add_entities(entities)


# ---------------------------------------------------------------------------
# Video routing: output → input source selector
# ---------------------------------------------------------------------------


class PureLinkOutputSourceSelect(CoordinatorEntity[PureLinkCoordinator], SelectEntity):
    """Select entity that lets the user pick which input feeds an output."""

    _attr_has_entity_name = True
    _attr_translation_key = "output_source"

    def __init__(
        self,
        coordinator: PureLinkCoordinator,
        entry: ConfigEntry,
        output_num: int,
    ) -> None:
        """Initialize the output source select."""
        super().__init__(coordinator)
        self._output_num = output_num

        self._attr_unique_id = f"{entry.entry_id}_output_{output_num}_source"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"PureLink Matrix ({entry.data.get('host', 'unknown')})",
            manufacturer="PureLink",
            model="PT-MA-HD44M",
        )

    @property
    def name(self) -> str | None:
        """Return the name of the select entity."""
        port_names = self.coordinator.data.get("port_names", {})
        output_names = port_names.get("outputs", {})
        display_name = output_names.get(
            str(self._output_num), f"Output {self._output_num}"
        )
        return f"{display_name} source"

    @property
    def options(self) -> list[str]:
        """Return the options list dynamically."""
        port_names = self.coordinator.data.get("port_names", {})
        input_names = port_names.get("inputs", {})
        return [
            f"Input {i} ({input_names.get(str(i), f'Input {i}')})"
            for i in range(1, NUM_INPUTS + 1)
        ]

    @property
    def current_option(self) -> str | None:
        """Return the currently selected input."""
        routing = self.coordinator.data.get("video_routing", {})
        current_input = routing.get(str(self._output_num), 1)

        port_names = self.coordinator.data.get("port_names", {})
        input_names = port_names.get("inputs", {})
        name = input_names.get(str(current_input), f"Input {current_input}")
        return f"Input {current_input} ({name})"

    async def async_select_option(self, option: str) -> None:
        """Switch the input for this output."""
        port_names = self.coordinator.data.get("port_names", {})
        input_names = port_names.get("inputs", {})
        input_port = None
        for i in range(1, NUM_INPUTS + 1):
            label = f"Input {i} ({input_names.get(str(i), f'Input {i}')})"
            if label == option:
                input_port = i
                break

        if input_port is None:
            return

        await self.coordinator.client.video.async_switch_matrix(
            output_port=self._output_num,
            input_port=input_port,
        )

        # Optimistically update the coordinator's cached data to prevent UI flashing
        if "video_routing" in self.coordinator.data:
            self.coordinator.data["video_routing"][str(self._output_num)] = input_port
            self.coordinator.async_set_updated_data(self.coordinator.data)

        # Wait 1 second to allow the matrix to update its status before we poll
        await asyncio.sleep(1.0)
        await self.coordinator.async_request_refresh()
