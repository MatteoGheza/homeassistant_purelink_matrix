"""Button platform for PureLink Matrix: preset recall."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from homeassistant.components.button import ButtonEntity

from .const import NUM_PRESETS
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
    """Set up the preset recall buttons."""
    coordinator = entry.runtime_data
    async_add_entities(
        PureLinkPresetButton(coordinator, preset)
        for preset in range(1, NUM_PRESETS + 1)
    )


class PureLinkPresetButton(PureLinkEntity, ButtonEntity):
    """Recall one of the routing presets stored in the matrix."""

    _attr_translation_key = "recall_preset"

    def __init__(self, coordinator: PureLinkCoordinator, preset_num: int) -> None:
        """Initialize the button."""
        super().__init__(coordinator, f"preset_{preset_num}")
        self._preset_num = preset_num
        preset_name = coordinator.port_names.get("presets", {}).get(
            str(preset_num), f"Preset {preset_num}"
        )
        self._attr_translation_placeholders = {"preset_name": preset_name}

    async def async_press(self) -> None:
        """Recall the preset."""
        await self.coordinator.async_send_command(
            lambda: self.coordinator.client.video.async_recall_preset(self._preset_num)
        )
        # Give the matrix a second to switch, then read the new routing.
        await asyncio.sleep(1)
        await self.coordinator.async_request_refresh()
