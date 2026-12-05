"""Fixtures for the PureLink Matrix tests."""

from __future__ import annotations

import copy
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.purelink_matrix.const import DOMAIN

if TYPE_CHECKING:
    from collections.abc import Generator

MAC = "46:58:4E:0A:0B:0C"

ENTRY_DATA = {
    "host": "192.168.1.50",
    "port": 80,
    "username": "admin",
    "password": "admin",
}

STATUS: dict[str, Any] = {
    "video_routing": {"1": 1, "2": 2, "3": 4, "4": 4},
    "audio_state": {str(i): {"hdmi": True, "de_embed": False} for i in range(1, 5)},
    "edid_config": {
        str(i): {"type": 0, "index": 0, "name": "Default1"} for i in range(1, 5)
    },
    "port_names": {
        "inputs": {"1": "Regia", "2": "Palco", "3": "Input3", "4": "Decoder"},
        "outputs": {"1": "Proiettore", "2": "Laterale", "3": "TV", "4": "Palco"},
        "presets": {"1": "RegiaAll", **{str(i): f"Preset{i}" for i in range(2, 9)}},
    },
    "network": {
        "dhcp": True,
        "ip": "192.168.1.50",
        "netmask": "255.255.255.0",
        "gateway": "192.168.1.1",
        "dns": "192.168.1.1",
        "mac": MAC,
    },
}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load custom integrations in every test."""


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """Return a config entry for the matrix."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="PureLink Matrix (192.168.1.50)",
        unique_id="46:58:4e:0a:0b:0c",
        data=dict(ENTRY_DATA),
    )


@pytest.fixture
def mock_client() -> Generator[MagicMock]:
    """Mock the library client in both the integration and the config flow."""
    client = MagicMock()
    client.async_login = AsyncMock(return_value=True)
    client.status.async_get_full_status = AsyncMock(
        side_effect=lambda: copy.deepcopy(STATUS)
    )
    client.status.data_crc = ["0", "0", "0", "0"]
    client.status.data_size = [0, 0, 0, 0]
    client.video.async_switch_matrix = AsyncMock(return_value=True)
    client.video.async_recall_preset = AsyncMock(return_value=True)
    with (
        patch("custom_components.purelink_matrix.PureLinkClient", return_value=client),
        patch(
            "custom_components.purelink_matrix.config_flow.PureLinkClient",
            return_value=client,
        ),
    ):
        yield client


@pytest.fixture
def mock_probe() -> Generator[AsyncMock]:
    """Mock the TCP reachability check (device switched on by default)."""
    with patch(
        "custom_components.purelink_matrix.coordinator.PureLinkCoordinator._async_probe",
        return_value=True,
    ) as probe:
        yield probe
