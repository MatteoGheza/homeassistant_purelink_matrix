"""Tests for setup, polling and entities of the PureLink Matrix integration."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.components.button import DOMAIN as BUTTON_DOMAIN
from homeassistant.components.button import SERVICE_PRESS
from homeassistant.components.select import (
    ATTR_OPTION,
    SERVICE_SELECT_OPTION,
)
from homeassistant.components.select import (
    DOMAIN as SELECT_DOMAIN,
)
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pypurelinkmatrix.exceptions import AuthenticationError, DeviceError
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.purelink_matrix.const import DOMAIN
from custom_components.purelink_matrix.coordinator import PureLinkCoordinator
from custom_components.purelink_matrix.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import ENTRY_DATA

if TYPE_CHECKING:
    from freezegun.api import FrozenDateTimeFactory
    from homeassistant.core import HomeAssistant


@pytest.fixture(autouse=True)
def no_sleep() -> None:
    """Skip the post-command delays."""
    with (
        patch("custom_components.purelink_matrix.select.asyncio.sleep", AsyncMock()),
        patch("custom_components.purelink_matrix.button.asyncio.sleep", AsyncMock()),
    ):
        yield


def _entity_id(hass: HomeAssistant, platform: str, unique_suffix: str) -> str:
    entry_id = hass.config_entries.async_entries(DOMAIN)[0].entry_id
    entity_id = er.async_get(hass).async_get_entity_id(
        platform, DOMAIN, f"{entry_id}_{unique_suffix}"
    )
    assert entity_id
    return entity_id


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_setup_online(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_probe: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Entities are named after the ports and presets on the device."""
    await _setup(hass, mock_config_entry)
    assert mock_config_entry.state is ConfigEntryState.LOADED

    entity_id = _entity_id(hass, "select", "output_3_source")
    assert entity_id == "select.purelink_matrix_192_168_1_50_tv_source"
    select = hass.states.get(entity_id)
    assert select.name == "PureLink Matrix (192.168.1.50) TV source"
    assert select.state == "Input 4 (Decoder)"
    assert select.attributes["options"] == [
        "Input 1 (Regia)",
        "Input 2 (Palco)",
        "Input 3 (Input3)",
        "Input 4 (Decoder)",
    ]
    button = hass.states.get(_entity_id(hass, "button", "preset_1"))
    assert button.name == "PureLink Matrix (192.168.1.50) Recall RegiaAll"

    entity_entry = er.async_get(hass).async_get(entity_id)
    device = dr.async_get(hass).async_get(entity_entry.device_id)
    assert (dr.CONNECTION_NETWORK_MAC, "46:58:4e:0a:0b:0c") in device.connections
    assert device.configuration_url == "http://192.168.1.50"


async def test_setup_while_device_off(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_probe: AsyncMock,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A switched-off matrix doesn't block setup and sends no HTTP requests."""
    mock_probe.return_value = False
    await _setup(hass, mock_config_entry)

    assert mock_config_entry.state is ConfigEntryState.LOADED
    entity_id = _entity_id(hass, "select", "output_1_source")
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE

    for _ in range(3):
        freezer.tick(timedelta(seconds=60))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    mock_client.status.async_get_full_status.assert_not_called()

    # Switched on: the entry reloads once to pick up names and MAC.
    mock_probe.return_value = True
    freezer.tick(timedelta(seconds=60))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    await hass.async_block_till_done()

    state = hass.states.get(_entity_id(hass, "select", "output_1_source"))
    assert state.state == "Input 1 (Regia)"
    assert state.name == "PureLink Matrix (192.168.1.50) Proiettore source"


async def test_device_goes_offline(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_probe: AsyncMock,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """When the matrix is switched off, entities become unavailable."""
    await _setup(hass, mock_config_entry)
    entity_id = _entity_id(hass, "select", "output_1_source")
    calls = mock_client.status.async_get_full_status.call_count

    mock_probe.return_value = False
    freezer.tick(timedelta(seconds=30))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE
    assert mock_client.status.async_get_full_status.call_count == calls


async def test_status_error_marks_unavailable(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_probe: AsyncMock,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A failed status read never shows made-up values."""
    await _setup(hass, mock_config_entry)
    entity_id = _entity_id(hass, "select", "output_3_source")

    mock_client.status.async_get_full_status.side_effect = DeviceError("empty body")
    freezer.tick(timedelta(seconds=30))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE


async def test_auth_failure_starts_reauth(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_probe: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Rejected credentials start a re-authentication flow."""
    mock_client.status.async_get_full_status.side_effect = AuthenticationError("nope")
    await _setup(hass, mock_config_entry)

    flows = hass.config_entries.flow.async_progress()
    assert len(flows) == 1
    assert flows[0]["context"]["source"] == SOURCE_REAUTH


async def test_select_option(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_probe: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Selecting an input routes it to the output."""
    await _setup(hass, mock_config_entry)
    entity_id = _entity_id(hass, "select", "output_2_source")

    await hass.services.async_call(
        SELECT_DOMAIN,
        SERVICE_SELECT_OPTION,
        {ATTR_ENTITY_ID: entity_id, ATTR_OPTION: "Input 4 (Decoder)"},
        blocking=True,
    )
    mock_client.video.async_switch_matrix.assert_awaited_once_with(
        output_port=2, input_port=4
    )


async def test_press_preset(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_probe: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Pressing a preset button recalls it."""
    await _setup(hass, mock_config_entry)
    await hass.services.async_call(
        BUTTON_DOMAIN,
        SERVICE_PRESS,
        {ATTR_ENTITY_ID: _entity_id(hass, "button", "preset_3")},
        blocking=True,
    )
    mock_client.video.async_recall_preset.assert_awaited_once_with(3)


async def test_command_failure(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_probe: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A rejected command surfaces as a Home Assistant error."""
    await _setup(hass, mock_config_entry)
    mock_client.video.async_recall_preset.side_effect = DeviceError("down")
    with pytest.raises(HomeAssistantError, match="did not accept the command"):
        await hass.services.async_call(
            BUTTON_DOMAIN,
            SERVICE_PRESS,
            {ATTR_ENTITY_ID: _entity_id(hass, "button", "preset_1")},
            blocking=True,
        )


async def test_unique_id_migrated_to_mac(
    hass: HomeAssistant, mock_client: MagicMock, mock_probe: AsyncMock
) -> None:
    """Entries created with host:port as unique ID move to the MAC."""
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id="192.168.1.50:80", data=dict(ENTRY_DATA)
    )
    await _setup(hass, entry)
    assert entry.unique_id == "46:58:4e:0a:0b:0c"


async def test_unload(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_probe: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The entry unloads cleanly."""
    await _setup(hass, mock_config_entry)
    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    assert mock_config_entry.state is ConfigEntryState.NOT_LOADED


async def test_diagnostics_redacted(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_probe: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Diagnostics don't leak credentials or addresses."""
    await _setup(hass, mock_config_entry)
    diag = await async_get_config_entry_diagnostics(hass, mock_config_entry)

    text = str(diag)
    for secret in ("admin", "192.168.1.50", "46:58:4E", "46:58:4e"):
        assert secret not in text
    assert diag["data"]["port_names"]["inputs"]["1"] == "Regia"


@pytest.mark.parametrize(
    ("side_effect", "reachable"),
    [(None, True), (ConnectionRefusedError, False), (TimeoutError, False)],
)
async def test_probe(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    side_effect: type[Exception] | None,
    reachable: bool,
) -> None:
    """The reachability check is a plain TCP connect to the web port."""
    mock_config_entry.add_to_hass(hass)
    coordinator = PureLinkCoordinator(
        hass, mock_config_entry, mock_client, "192.168.1.50", 80
    )
    writer = MagicMock(wait_closed=AsyncMock())
    with patch(
        "custom_components.purelink_matrix.coordinator.asyncio.open_connection",
        AsyncMock(return_value=(MagicMock(), writer), side_effect=side_effect),
    ) as open_connection:
        assert await coordinator._async_probe() is reachable
    open_connection.assert_awaited_once_with("192.168.1.50", 80)
    assert writer.close.called is reachable
