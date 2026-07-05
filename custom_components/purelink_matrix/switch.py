"""Switch platform for PureLink Matrix — audio toggles."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import PureLinkCoordinator

_LOGGER = logging.getLogger(__name__)

NUM_OUTPUTS = 4


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up PureLink Matrix switch entities."""
    coordinator: PureLinkCoordinator = hass.data[DOMAIN][entry.entry_id]

    port_names: dict[str, Any] = coordinator.data.get("port_names", {})
    output_names: dict[str, str] = port_names.get("outputs", {})

    entities: list[SwitchEntity] = []

    for output in range(1, NUM_OUTPUTS + 1):
        display_name = output_names.get(str(output), f"Output {output}")
        entities.append(
            PureLinkHdmiAudioSwitch(coordinator, entry, output, display_name)
        )
        entities.append(
            PureLinkDeEmbedAudioSwitch(coordinator, entry, output, display_name)
        )

    async_add_entities(entities)


# ---------------------------------------------------------------------------
# HDMI audio enable / disable
# ---------------------------------------------------------------------------


class PureLinkHdmiAudioSwitch(CoordinatorEntity[PureLinkCoordinator], SwitchEntity):
    """Switch entity for toggling HDMI audio on an output."""

    _attr_has_entity_name = True
    _attr_translation_key = "hdmi_audio"

    def __init__(
        self,
        coordinator: PureLinkCoordinator,
        entry: ConfigEntry,
        output_num: int,
        output_display_name: str,
    ) -> None:
        """Initialize the HDMI audio switch."""
        super().__init__(coordinator)
        self._output_num = output_num

        self._attr_unique_id = f"{entry.entry_id}_output_{output_num}_hdmi_audio"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"PureLink Matrix ({entry.data.get('host', 'unknown')})",
            manufacturer="PureLink",
            model="PT-MA-HD44M",
        )
        self._attr_name = f"{output_display_name} HDMI audio"

    @property
    def is_on(self) -> bool:
        """Return True if HDMI audio is enabled."""
        audio_state = self.coordinator.data.get("audio_state", {})
        output_state = audio_state.get(str(self._output_num), {})
        return output_state.get("hdmi", False)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable HDMI audio on this output."""
        await self.coordinator.client.audio.async_set_hdmi_output(
            output=self._output_num, enabled=True
        )
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable HDMI audio on this output."""
        await self.coordinator.client.audio.async_set_hdmi_output(
            output=self._output_num, enabled=False
        )
        await self.coordinator.async_request_refresh()


# ---------------------------------------------------------------------------
# De-embedded audio enable / disable
# ---------------------------------------------------------------------------


class PureLinkDeEmbedAudioSwitch(CoordinatorEntity[PureLinkCoordinator], SwitchEntity):
    """Switch entity for toggling de-embedded audio on an output."""

    _attr_has_entity_name = True
    _attr_translation_key = "de_embed_audio"

    def __init__(
        self,
        coordinator: PureLinkCoordinator,
        entry: ConfigEntry,
        output_num: int,
        output_display_name: str,
    ) -> None:
        """Initialize the de-embed audio switch."""
        super().__init__(coordinator)
        self._output_num = output_num

        self._attr_unique_id = f"{entry.entry_id}_output_{output_num}_de_embed_audio"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"PureLink Matrix ({entry.data.get('host', 'unknown')})",
            manufacturer="PureLink",
            model="PT-MA-HD44M",
        )
        self._attr_name = f"{output_display_name} de-embed audio"

    @property
    def is_on(self) -> bool:
        """Return True if de-embedded audio is enabled."""
        audio_state = self.coordinator.data.get("audio_state", {})
        output_state = audio_state.get(str(self._output_num), {})
        return output_state.get("de_embed", False)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable de-embedded audio on this output."""
        await self.coordinator.client.audio.async_set_de_embed_output(
            output=self._output_num, enabled=True
        )
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable de-embedded audio on this output."""
        await self.coordinator.client.audio.async_set_de_embed_output(
            output=self._output_num, enabled=False
        )
        await self.coordinator.async_request_refresh()
