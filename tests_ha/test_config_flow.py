"""Config flow tests (run with pytest-homeassistant-custom-component)."""

from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant import config_entries
from homeassistant.const import CONF_API_KEY, CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.dawarich_companion.api import (
    DawarichAuthError,
    DawarichConnectionError,
    DawarichForbidden,
    DawarichUnexpectedResponse,
)
from custom_components.dawarich_companion.const import CONF_VERIFY_SSL, DOMAIN

USER_INPUT = {CONF_URL: "https://dawarich.example/", CONF_API_KEY: "secret-key-123456", CONF_VERIFY_SSL: True}
CLIENT = "custom_components.dawarich_companion.config_flow.DawarichClient"


@pytest.fixture
def client():
    with patch(CLIENT) as cls:
        inst = cls.return_value
        inst.stats = AsyncMock(return_value={"totalDistanceKm": 1})
        inst.me = AsyncMock(return_value={"email": "me@example.org"})
        yield inst


@pytest.fixture(autouse=True)
def no_setup():
    with patch("custom_components.dawarich_companion.async_setup_entry", return_value=True):
        yield


async def test_user_flow(hass: HomeAssistant, client) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Dawarich (me@example.org)"
    assert result["data"][CONF_URL] == "https://dawarich.example"
    assert result["result"].unique_id == "https://dawarich.example|me@example.org"


@pytest.mark.parametrize(("error", "key"), [
    (DawarichAuthError("x"), "invalid_auth"),
    (DawarichForbidden("x"), "invalid_auth"),
    (DawarichConnectionError("x"), "cannot_connect"),
    (DawarichUnexpectedResponse("x"), "not_dawarich"),
])
async def test_user_flow_errors(hass: HomeAssistant, client, error, key) -> None:
    client.stats.side_effect = error
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": key}
    client.stats.side_effect = None
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_already_configured(hass: HomeAssistant, client) -> None:
    MockConfigEntry(domain=DOMAIN, unique_id="https://dawarich.example|me@example.org", data=USER_INPUT).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth(hass: HomeAssistant, client) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id="u", data=USER_INPUT)
    entry.add_to_hass(hass)
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_API_KEY: "new-key"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_API_KEY] == "new-key"


async def test_reconfigure(hass: HomeAssistant, client) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id="u", data=USER_INPUT)
    entry.add_to_hass(hass)
    result = await entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"
    new = {CONF_URL: "https://new.example/", CONF_API_KEY: "k2", CONF_VERIFY_SSL: False}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], new)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_URL] == "https://new.example"
    assert entry.data[CONF_VERIFY_SSL] is False
