"""Base entity for PureLink Matrix."""

from __future__ import annotations

from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER, MODEL
from .coordinator import PureLinkCoordinator


class PureLinkEntity(CoordinatorEntity[PureLinkCoordinator]):
    """Common device info and naming for all PureLink entities."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: PureLinkCoordinator, key: str) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"

        port = f":{coordinator.port}" if coordinator.port != 80 else ""  # noqa: PLR2004
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer=MANUFACTURER,
            model=MODEL,
            configuration_url=f"http://{coordinator.host}{port}",
        )
        if mac := coordinator.mac:
            self._attr_device_info["connections"] = {(CONNECTION_NETWORK_MAC, mac)}
