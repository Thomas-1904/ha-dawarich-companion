"""Config flow for Dawarich Companion."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_API_KEY, CONF_URL
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    DawarichAuthError,
    DawarichClient,
    DawarichConnectionError,
    DawarichError,
    DawarichForbidden,
    DawarichUnexpectedResponse,
)
from .const import (
    CONF_FORWARD_ENTITIES,
    CONF_FORWARD_MIN_DISTANCE,
    CONF_PLACE_RADIUS,
    CONF_PRESENCE_ENTITY,
    CONF_TRIP_DISTANCE,
    CONF_AUTO_CONFIRM_ZONES,
    CONF_IMPORT_STATISTICS,
    DEFAULT_TRIP_DISTANCE,
    DEFAULT_AUTO_CONFIRM_ZONES,
    DEFAULT_IMPORT_STATISTICS,
    CONF_REPAIR_ON_STALE,
    CONF_SCAN_INTERVAL,
    CONF_STALE_HOURS,
    CONF_VERIFY_SSL,
    CONF_VISIT_DAYS,
    DEFAULT_FORWARD_MIN_DISTANCE,
    DEFAULT_PLACE_RADIUS,
    DEFAULT_REPAIR_ON_STALE,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_STALE_HOURS,
    DEFAULT_VISIT_DAYS,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)


class DawarichCompanionConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow."""

    VERSION = 1

    async def _validate(self, url: str, api_key: str, verify_ssl: bool) -> tuple[dict[str, str], str | None]:
        """Return (errors, account label)."""
        session = async_get_clientsession(self.hass, verify_ssl=verify_ssl)
        client = DawarichClient(session, url, api_key, verify_ssl)
        try:
            stats = await client.stats()
        except (DawarichAuthError, DawarichForbidden):
            return {"base": "invalid_auth"}, None
        except DawarichUnexpectedResponse:
            return {"base": "not_dawarich"}, None
        except DawarichConnectionError:
            return {"base": "cannot_connect"}, None
        except DawarichError:
            _LOGGER.exception("Unexpected Dawarich response")
            return {"base": "unknown"}, None
        if not isinstance(stats, dict) or "totalDistanceKm" not in stats:
            return {"base": "not_dawarich"}, None
        label = None
        try:
            me = await client.me()
            me = me if isinstance(me, dict) else {}
            user = me.get("user") if isinstance(me.get("user"), dict) else me
            label = user.get("email")
        except DawarichError:
            label = None
        return {}, label

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """First step: server and API key."""
        errors: dict[str, str] = {}
        if user_input is not None:
            url = user_input[CONF_URL].strip().rstrip("/")
            errors, label = await self._validate(url, user_input[CONF_API_KEY], user_input[CONF_VERIFY_SSL])
            if not errors:
                await self.async_set_unique_id(f"{url}|{label or user_input[CONF_API_KEY][-6:]}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"Dawarich ({label})" if label else "Dawarich",
                    data={CONF_URL: url, CONF_API_KEY: user_input[CONF_API_KEY], CONF_VERIFY_SSL: user_input[CONF_VERIFY_SSL]},
                )
        schema = vol.Schema(
            {
                vol.Required(CONF_URL, default=(user_input or {}).get(CONF_URL, "")): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.URL)
                ),
                vol.Required(CONF_API_KEY): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
                vol.Required(CONF_VERIFY_SSL, default=True): bool,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Start reauth when the API key was rejected."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for a new API key."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            errors, _ = await self._validate(entry.data[CONF_URL], user_input[CONF_API_KEY], entry.data.get(CONF_VERIFY_SSL, True))
            if not errors:
                return self.async_update_reload_and_abort(entry, data_updates={CONF_API_KEY: user_input[CONF_API_KEY]})
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {vol.Required(CONF_API_KEY): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))}
            ),
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change server address, API key or SSL check without removing the integration."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            url = user_input[CONF_URL].strip().rstrip("/")
            errors, _ = await self._validate(url, user_input[CONF_API_KEY], user_input[CONF_VERIFY_SSL])
            if not errors:
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={
                        CONF_URL: url,
                        CONF_API_KEY: user_input[CONF_API_KEY],
                        CONF_VERIFY_SSL: user_input[CONF_VERIFY_SSL],
                    },
                )
        schema = vol.Schema(
            {
                vol.Required(CONF_URL, default=entry.data[CONF_URL]): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.URL)
                ),
                vol.Required(CONF_API_KEY): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
                vol.Required(CONF_VERIFY_SSL, default=entry.data.get(CONF_VERIFY_SSL, True)): bool,
            }
        )
        return self.async_show_form(step_id="reconfigure", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> DawarichOptionsFlow:
        """Return the options flow."""
        return DawarichOptionsFlow()


class DawarichOptionsFlow(OptionsFlow):
    """Polling interval, tracking watchdog and visit window."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            data = dict(user_input)
            for key in (CONF_SCAN_INTERVAL, CONF_STALE_HOURS, CONF_VISIT_DAYS, CONF_FORWARD_MIN_DISTANCE, CONF_PLACE_RADIUS, CONF_TRIP_DISTANCE):
                if key in data:
                    data[key] = int(data[key])
            data[CONF_FORWARD_ENTITIES] = list(data.get(CONF_FORWARD_ENTITIES) or [])
            return self.async_create_entry(data=data)
        opts = self.config_entry.options
        box = NumberSelectorMode.BOX
        schema = vol.Schema(
            {
                vol.Required(CONF_SCAN_INTERVAL, default=opts.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)): NumberSelector(
                    NumberSelectorConfig(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL, step=1, unit_of_measurement="min", mode=box)
                ),
                vol.Required(CONF_STALE_HOURS, default=opts.get(CONF_STALE_HOURS, DEFAULT_STALE_HOURS)): NumberSelector(
                    NumberSelectorConfig(min=1, max=72, step=1, unit_of_measurement="h", mode=box)
                ),
                vol.Required(
                    CONF_REPAIR_ON_STALE, default=opts.get(CONF_REPAIR_ON_STALE, DEFAULT_REPAIR_ON_STALE)
                ): BooleanSelector(),
                vol.Optional(
                    CONF_PRESENCE_ENTITY, description={"suggested_value": opts.get(CONF_PRESENCE_ENTITY)}
                ): EntitySelector(EntitySelectorConfig(domain=["device_tracker", "person"])),
                vol.Required(CONF_VISIT_DAYS, default=opts.get(CONF_VISIT_DAYS, DEFAULT_VISIT_DAYS)): NumberSelector(
                    NumberSelectorConfig(min=1, max=31, step=1, unit_of_measurement="d", mode=box)
                ),
                vol.Required(CONF_PLACE_RADIUS, default=opts.get(CONF_PLACE_RADIUS, DEFAULT_PLACE_RADIUS)): NumberSelector(
                    NumberSelectorConfig(min=25, max=1000, step=25, unit_of_measurement="m", mode=box)
                ),
                vol.Required(
                    CONF_AUTO_CONFIRM_ZONES, default=opts.get(CONF_AUTO_CONFIRM_ZONES, DEFAULT_AUTO_CONFIRM_ZONES)
                ): BooleanSelector(),
                vol.Required(CONF_TRIP_DISTANCE, default=opts.get(CONF_TRIP_DISTANCE, DEFAULT_TRIP_DISTANCE)): NumberSelector(
                    NumberSelectorConfig(min=10, max=2000, step=10, unit_of_measurement="km", mode=box)
                ),
                vol.Required(
                    CONF_IMPORT_STATISTICS, default=opts.get(CONF_IMPORT_STATISTICS, DEFAULT_IMPORT_STATISTICS)
                ): BooleanSelector(),
                vol.Optional(CONF_FORWARD_ENTITIES, default=opts.get(CONF_FORWARD_ENTITIES, [])): EntitySelector(
                    EntitySelectorConfig(domain=["device_tracker", "person"], multiple=True)
                ),
                vol.Required(
                    CONF_FORWARD_MIN_DISTANCE, default=opts.get(CONF_FORWARD_MIN_DISTANCE, DEFAULT_FORWARD_MIN_DISTANCE)
                ): NumberSelector(NumberSelectorConfig(min=5, max=1000, step=5, unit_of_measurement="m", mode=box)),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
