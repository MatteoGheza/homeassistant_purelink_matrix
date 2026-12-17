"""Config flow for PureLink Matrix."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from pypurelinkmatrix import PureLinkClient
from pypurelinkmatrix.exceptions import (
    AuthenticationError,
    PureLinkError,
    ValidationError,
)

from .const import DEFAULT_PASSWORD, DEFAULT_PORT, DEFAULT_USERNAME, DOMAIN

if TYPE_CHECKING:
    from collections.abc import Mapping

    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

TIMEOUT = 15

CONNECTION_SCHEMA = {
    vol.Required(CONF_HOST): str,
    vol.Required(CONF_PORT, default=DEFAULT_PORT): vol.All(
        vol.Coerce(int), vol.Range(min=1, max=65535)
    ),
}
CREDENTIALS_SCHEMA = {
    vol.Required(CONF_USERNAME, default=DEFAULT_USERNAME): str,
    vol.Required(CONF_PASSWORD, default=DEFAULT_PASSWORD): TextSelector(
        TextSelectorConfig(type=TextSelectorType.PASSWORD)
    ),
}


class CannotConnectError(Exception):
    """The device could not be reached."""


class InvalidAuthError(Exception):
    """The device rejected the credentials."""


class InvalidFormatError(Exception):
    """The credentials do not match the device's allowed format."""


async def _async_read_unique_id(hass: HomeAssistant, data: Mapping[str, Any]) -> str:
    """
    Log in, read the status and return a unique ID for the device.

    The MAC address is used when the device reports it, host:port otherwise.
    """
    host, port = data[CONF_HOST], data[CONF_PORT]
    try:
        client = PureLinkClient(
            websession=async_get_clientsession(hass),
            host=f"{host}:{port}" if port != 80 else host,  # noqa: PLR2004
            username=data[CONF_USERNAME],
            password=data[CONF_PASSWORD],
        )
        async with asyncio.timeout(TIMEOUT):
            await client.async_login()
            status = await client.status.async_get_full_status()
    except ValidationError as err:
        raise InvalidFormatError from err
    except AuthenticationError as err:
        raise InvalidAuthError from err
    except (PureLinkError, TimeoutError) as err:
        raise CannotConnectError from err

    if mac := status.get("network", {}).get("mac"):
        return format_mac(mac)
    return f"{host}:{port}"


class PureLinkMatrixConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for PureLink Matrix."""

    VERSION = 1

    async def _async_validate(
        self, data: Mapping[str, Any], errors: dict[str, str]
    ) -> str | None:
        """Return the device unique ID, or fill ``errors`` and return None."""
        try:
            return await _async_read_unique_id(self.hass, data)
        except CannotConnectError:
            errors["base"] = "cannot_connect"
        except InvalidAuthError:
            errors["base"] = "invalid_auth"
        except InvalidFormatError:
            errors["base"] = "invalid_format"
        except Exception:
            _LOGGER.exception("Unexpected exception")
            errors["base"] = "unknown"
        return None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the connection details."""
        errors: dict[str, str] = {}

        if user_input is not None and (
            unique_id := await self._async_validate(user_input, errors)
        ):
            await self.async_set_unique_id(unique_id)
            # Same matrix at a new address: update it instead of adding it twice.
            self._abort_if_unique_id_configured(
                updates={
                    CONF_HOST: user_input[CONF_HOST],
                    CONF_PORT: user_input[CONF_PORT],
                }
            )
            return self.async_create_entry(
                title=f"PureLink Matrix ({user_input[CONF_HOST]})",
                data=user_input,
            )

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({**CONNECTION_SCHEMA, **CREDENTIALS_SCHEMA}), user_input
            ),
            errors=errors,
        )

    async def async_step_reauth(
        self,
        entry_data: Mapping[str, Any],  # noqa: ARG002
    ) -> ConfigFlowResult:
        """Start re-authentication after the device rejected the credentials."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for new credentials."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()

        if user_input is not None:
            data = {**entry.data, **user_input}
            if await self._async_validate(data, errors):
                return self.async_update_reload_and_abort(
                    entry, data_updates=user_input
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(CREDENTIALS_SCHEMA),
                user_input or {CONF_USERNAME: entry.data[CONF_USERNAME]},
            ),
            description_placeholders={"host": entry.data[CONF_HOST]},
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the address or credentials of the matrix."""
        errors: dict[str, str] = {}
        entry = self._get_reconfigure_entry()

        if user_input is not None and (
            unique_id := await self._async_validate(user_input, errors)
        ):
            await self.async_set_unique_id(unique_id)
            # Entries created before the MAC was used still have host:port:
            # only refuse a different device when both IDs are MACs.
            if _is_mac(entry.unique_id) and _is_mac(unique_id):
                self._abort_if_unique_id_mismatch(reason="wrong_device")
            return self.async_update_reload_and_abort(
                entry,
                unique_id=unique_id,
                data_updates=user_input,
            )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({**CONNECTION_SCHEMA, **CREDENTIALS_SCHEMA}),
                user_input or entry.data,
            ),
            errors=errors,
        )


def _is_mac(value: str | None) -> bool:
    """Return True if value looks like a formatted MAC address."""
    return value is not None and value.count(":") == 5  # noqa: PLR2004
