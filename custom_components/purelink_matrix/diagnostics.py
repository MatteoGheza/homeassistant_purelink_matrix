"""Diagnostics for PureLink Matrix."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from . import PureLinkConfigEntry

TO_REDACT = {
    CONF_HOST,
    CONF_PASSWORD,
    CONF_USERNAME,
    "unique_id",
    "ip",
    "gateway",
    "dns",
    "mac",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,  # noqa: ARG001
    entry: PureLinkConfigEntry,
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator = entry.runtime_data
    return {
        "entry": async_redact_data(
            {"unique_id": entry.unique_id, "data": dict(entry.data)}, TO_REDACT
        ),
        "last_update_success": coordinator.last_update_success,
        "update_interval": str(coordinator.update_interval),
        "data": async_redact_data(coordinator.data or {}, TO_REDACT),
        "crc": list(coordinator.client.status.data_crc),
        "block_sizes": list(coordinator.client.status.data_size),
    }
