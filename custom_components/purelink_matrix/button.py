"""Button platform for PureLink Matrix — preset recall."""

from __future__ import annotations

import asyncio
import logging

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import PureLinkCoordinator

_LOGGER = logging.getLogger(__name__)

NUM_PRESETS = 8


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up PureLink Matrix button entities."""
    coordinator: PureLinkCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities: list[ButtonEntity] = []

    for preset in range(1, NUM_PRESETS + 1):
        entities.append(
            PureLinkPresetButton(
                coordinator,
                entry,
                preset,
            )
        )

    async_add_entities(entities)


class PureLinkPresetButton(CoordinatorEntity[PureLinkCoordinator], ButtonEntity):
    """Button entity that recalls a specific matrix routing preset."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: PureLinkCoordinator,
        entry: ConfigEntry,
        preset_num: int,
    ) -> None:
        """Initialize the preset button."""
        super().__init__(coordinator)
        self._preset_num = preset_num

        self._attr_unique_id = f"{entry.entry_id}_preset_{preset_num}"
        self.entity_id = f"button.purelink_preset_{preset_num}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"PureLink Matrix ({entry.data.get('host', 'unknown')})",
            manufacturer="PureLink",
            model="PT-MA-HD44M",
        )

    @property
    def name(self) -> str:
        """Return the name of the button dynamically."""
        port_names = self.coordinator.data.get("port_names", {})
        presets = port_names.get("presets", {})
        preset_name = presets.get(str(self._preset_num), f"Preset {self._preset_num}")
        return f"Recall {preset_name}"

    async def async_press(self) -> None:
        """Recall the preset."""
        await self.coordinator.client.video.async_recall_preset(self._preset_num)

        # Recalling a preset changes the routing, so wait a second for the switch
        # to complete, then poll the device for updated routing/state.
        # await asyncio.sleep(1.0)
        await self.coordinator.async_request_refresh()
