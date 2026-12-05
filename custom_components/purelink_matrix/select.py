"""Select platform for PureLink Matrix: video routing, one select per output."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from homeassistant.components.select import SelectEntity

from .const import NUM_INPUTS, NUM_OUTPUTS
from .entity import PureLinkEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import PureLinkConfigEntry
    from .coordinator import PureLinkCoordinator

# One command at a time: the device does not cope with concurrent requests.
PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: PureLinkConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the output source selects."""
    coordinator = entry.runtime_data
    async_add_entities(
        PureLinkOutputSourceSelect(coordinator, output)
        for output in range(1, NUM_OUTPUTS + 1)
    )


class PureLinkOutputSourceSelect(PureLinkEntity, SelectEntity):
    """Pick which input feeds an output."""

    _attr_translation_key = "output_source"

    def __init__(self, coordinator: PureLinkCoordinator, output_num: int) -> None:
        """Initialize the select."""
        super().__init__(coordinator, f"output_{output_num}_source")
        self._output_num = output_num
        output_name = coordinator.port_names.get("outputs", {}).get(
            str(output_num), f"Output {output_num}"
        )
        self._attr_translation_placeholders = {"output_name": output_name}

    def _label(self, input_num: int) -> str:
        name = self.coordinator.port_names.get("inputs", {}).get(
            str(input_num), f"Input {input_num}"
        )
        return f"Input {input_num} ({name})"

    @property
    def options(self) -> list[str]:
        """Return one option per input, labelled with its name on the device."""
        return [self._label(i) for i in range(1, NUM_INPUTS + 1)]

    @property
    def current_option(self) -> str | None:
        """Return the input currently routed to this output."""
        routing = (self.coordinator.data or {}).get("video_routing", {})
        if (current := routing.get(str(self._output_num))) is None:
            return None
        return self._label(current)

    async def async_select_option(self, option: str) -> None:
        """Route the chosen input to this output."""
        input_num = self.options.index(option) + 1

        await self.coordinator.async_send_command(
            lambda: self.coordinator.client.video.async_switch_matrix(
                output_port=self._output_num, input_port=input_num
            )
        )

        # Show the new routing right away, then confirm it with the device.
        if self.coordinator.data and "video_routing" in self.coordinator.data:
            self.coordinator.data["video_routing"][str(self._output_num)] = input_num
            self.coordinator.async_set_updated_data(self.coordinator.data)
        await asyncio.sleep(1)
        await self.coordinator.async_request_refresh()
