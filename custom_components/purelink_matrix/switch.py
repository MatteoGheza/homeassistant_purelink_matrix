"""
Switch platform for PureLink Matrix: per-output audio toggles.

Not loaded yet (see PLATFORMS in __init__.py): the audio commands have not been
verified on a real device.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.switch import SwitchEntity

from .const import NUM_OUTPUTS
from .entity import PureLinkEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import PureLinkConfigEntry
    from .coordinator import PureLinkCoordinator

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: PureLinkConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the audio switches."""
    coordinator = entry.runtime_data
    async_add_entities(
        PureLinkAudioSwitch(coordinator, output, kind)
        for output in range(1, NUM_OUTPUTS + 1)
        for kind in ("hdmi", "de_embed")
    )


class PureLinkAudioSwitch(PureLinkEntity, SwitchEntity):
    """Enable or disable HDMI or de-embedded audio on an output."""

    def __init__(
        self, coordinator: PureLinkCoordinator, output_num: int, kind: str
    ) -> None:
        """Initialize the switch."""
        super().__init__(coordinator, f"output_{output_num}_{kind}_audio")
        self._output_num = output_num
        self._kind = kind
        self._attr_translation_key = f"{kind}_audio"
        output_name = coordinator.port_names.get("outputs", {}).get(
            str(output_num), f"Output {output_num}"
        )
        self._attr_translation_placeholders = {"output_name": output_name}

    @property
    def is_on(self) -> bool | None:
        """Return True if this audio output is enabled."""
        audio = (self.coordinator.data or {}).get("audio_state", {})
        return audio.get(str(self._output_num), {}).get(self._kind)

    async def _async_set(self, *, enabled: bool) -> None:
        audio = self.coordinator.client.audio
        setter = (
            audio.async_set_hdmi_output
            if self._kind == "hdmi"
            else audio.async_set_de_embed_output
        )
        await self.coordinator.async_send_command(
            lambda: setter(output=self._output_num, enabled=enabled)
        )
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self, **kwargs: Any) -> None:  # noqa: ARG002
        """Enable audio on this output."""
        await self._async_set(enabled=True)

    async def async_turn_off(self, **kwargs: Any) -> None:  # noqa: ARG002
        """Disable audio on this output."""
        await self._async_set(enabled=False)
