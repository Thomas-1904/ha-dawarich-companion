"""Companion for Dawarich – rich Dawarich integration for Home Assistant."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import CONF_API_KEY, CONF_URL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv, issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .api import DawarichClient
from .const import (
    CARD_FILE,
    CARD_URL,
    CONF_FORWARD_ENTITIES,
    CONF_FORWARD_MIN_DISTANCE,
    CONF_VERIFY_SSL,
    MAP_CARD_FILE,
    MAP_CARD_URL,
    YEAR_CARD_FILE,
    YEAR_CARD_URL,
    DEFAULT_FORWARD_MIN_DISTANCE,
    DOMAIN,
    VERSION,
)
from .coordinator import STORE_VERSION, DawarichConfigEntry, DawarichCoordinator
from .forward import PointForwarder
from .sentences import async_forget_sentences, async_refresh_installed_sentences
from .services import async_setup_services

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.CALENDAR,
    Platform.DEVICE_TRACKER,
    Platform.EVENT,
    Platform.IMAGE,
    Platform.SENSOR,
    Platform.UPDATE,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register actions and the bundled cards (Assist intents come from intent.py)."""
    async_setup_services(hass)
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(CARD_URL, str(Path(__file__).parent / CARD_FILE), cache_headers=False),
            StaticPathConfig(YEAR_CARD_URL, str(Path(__file__).parent / YEAR_CARD_FILE), cache_headers=False),
            StaticPathConfig(MAP_CARD_URL, str(Path(__file__).parent / MAP_CARD_FILE), cache_headers=False),
        ]
    )
    add_extra_js_url(hass, f"{CARD_URL}?v={VERSION}")
    add_extra_js_url(hass, f"{YEAR_CARD_URL}?v={VERSION}")
    add_extra_js_url(hass, f"{MAP_CARD_URL}?v={VERSION}")
    return True


SENTENCES_CHECKED = f"{DOMAIN}_sentences_checked"


async def async_setup_entry(hass: HomeAssistant, entry: DawarichConfigEntry) -> bool:
    """Set up one Dawarich account."""
    verify_ssl = entry.data.get(CONF_VERIFY_SSL, True)
    session = async_get_clientsession(hass, verify_ssl=verify_ssl)
    client = DawarichClient(session, entry.data[CONF_URL], entry.data[CONF_API_KEY], verify_ssl)
    if not hass.data.get(SENTENCES_CHECKED):
        hass.data[SENTENCES_CHECKED] = True
        entry.async_create_background_task(hass, async_refresh_installed_sentences(hass), f"{DOMAIN} sentences")
    coordinator = DawarichCoordinator(hass, entry, client)
    await coordinator.async_load_store()
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    forward = entry.options.get(CONF_FORWARD_ENTITIES) or []
    if forward:
        forwarder = PointForwarder(
            hass, client, list(forward), float(entry.options.get(CONF_FORWARD_MIN_DISTANCE, DEFAULT_FORWARD_MIN_DISTANCE)),
            entry.entry_id,
        )
        coordinator.forwarder = forwarder
        entry.async_on_unload(forwarder.async_start())

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: DawarichConfigEntry) -> bool:
    """Unload a config entry."""
    await entry.runtime_data.async_save_store()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: DawarichConfigEntry) -> None:
    """Clean up when the account is removed: stored trips and open repair notices."""
    await Store(hass, STORE_VERSION, f"{DOMAIN}.{entry.entry_id}").async_remove()
    if not [e for e in hass.config_entries.async_entries(DOMAIN) if e.entry_id != entry.entry_id]:
        await async_forget_sentences(hass)
    for domain, issue_id in list(ir.async_get(hass).issues):
        if domain == DOMAIN and entry.entry_id in issue_id:
            ir.async_delete_issue(hass, domain, issue_id)


async def _async_reload(hass: HomeAssistant, entry: DawarichConfigEntry) -> None:
    """Reload after options changed."""
    await hass.config_entries.async_reload(entry.entry_id)
