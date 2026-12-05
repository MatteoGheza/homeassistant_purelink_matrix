"""Tests for the PureLink Matrix config flow."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType
from pypurelinkmatrix.exceptions import (
    AuthenticationError,
    DeviceError,
    PureLinkConnectionError,
    ValidationError,
)

from custom_components.purelink_matrix.const import DOMAIN

from .conftest import ENTRY_DATA

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant_custom_component.common import MockConfigEntry


async def test_user_flow(hass: HomeAssistant, mock_client: MagicMock) -> None:
    """A new matrix is added with its MAC as unique ID."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {}

    with patch(
        "custom_components.purelink_matrix.async_setup_entry", return_value=True
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], ENTRY_DATA
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "PureLink Matrix (192.168.1.50)"
    assert result["data"] == ENTRY_DATA
    assert result["result"].unique_id == "46:58:4e:0a:0b:0c"


@pytest.mark.parametrize(
    ("side_effect", "error"),
    [
        (PureLinkConnectionError("down"), "cannot_connect"),
        (DeviceError("garbage"), "cannot_connect"),
        (TimeoutError, "cannot_connect"),
        (AuthenticationError("nope"), "invalid_auth"),
        (RuntimeError("boom"), "unknown"),
    ],
)
async def test_user_flow_errors(
    hass: HomeAssistant, mock_client: MagicMock, side_effect: Exception, error: str
) -> None:
    """Errors are shown on the form and the flow can recover."""
    mock_client.async_login.side_effect = side_effect
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], ENTRY_DATA
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}

    mock_client.async_login.side_effect = None
    with patch(
        "custom_components.purelink_matrix.async_setup_entry", return_value=True
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], ENTRY_DATA
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_user_flow_invalid_format(hass: HomeAssistant) -> None:
    """Credentials the device would not accept are refused locally."""
    with patch(
        "custom_components.purelink_matrix.config_flow.PureLinkClient",
        side_effect=ValidationError("bad"),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {**ENTRY_DATA, "password": "has space"}
        )
    assert result["errors"] == {"base": "invalid_format"}


async def test_user_flow_already_configured_updates_host(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    """Adding the same matrix at a new address updates the existing entry."""
    mock_config_entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**ENTRY_DATA, "host": "192.168.1.60"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert mock_config_entry.data["host"] == "192.168.1.60"


async def test_reauth_flow(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    """New credentials are stored after a successful login."""
    mock_config_entry.add_to_hass(hass)
    result = await mock_config_entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"

    mock_client.async_login.side_effect = AuthenticationError("nope")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"username": "admin", "password": "wrong"}
    )
    assert result["errors"] == {"base": "invalid_auth"}

    mock_client.async_login.side_effect = None
    with patch(
        "custom_components.purelink_matrix.async_setup_entry", return_value=True
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"username": "admin", "password": "new_pass"}
        )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert mock_config_entry.data["password"] == "new_pass"


async def test_reconfigure_flow(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    """The address can be changed."""
    mock_config_entry.add_to_hass(hass)
    result = await mock_config_entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"

    with patch(
        "custom_components.purelink_matrix.async_setup_entry", return_value=True
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {**ENTRY_DATA, "host": "matrix.local"}
        )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert mock_config_entry.data["host"] == "matrix.local"


async def test_reconfigure_flow_wrong_device(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    """Pointing an entry at a different matrix is refused."""
    mock_config_entry.add_to_hass(hass)
    other = await mock_client.status.async_get_full_status()
    other["network"]["mac"] = "46:58:4E:FF:FF:FF"
    mock_client.status.async_get_full_status.side_effect = None
    mock_client.status.async_get_full_status.return_value = other

    result = await mock_config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**ENTRY_DATA, "host": "192.168.1.99"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "wrong_device"
    assert mock_config_entry.data["host"] == "192.168.1.50"
