"""Shows when a newer Dawarich server release is available (display only, no install)."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from aiohttp import ClientError, ClientTimeout

from homeassistant.components.update import UpdateEntity, UpdateEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval

from .coordinator import DawarichConfigEntry
from .entity import DawarichEntity

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 0

RELEASES_URL = "https://api.github.com/repos/Freika/dawarich/releases/latest"
CHECK_INTERVAL = timedelta(hours=12)
TIMEOUT = ClientTimeout(total=20)


def clean_version(value: str | None) -> str | None:
    """'v1.22.0' -> '1.22.0'; empty stays None."""
    value = (value or "").strip()
    if value[:1] in ("v", "V"):
        value = value[1:]
    return value or None


async def async_fetch_latest_release(hass: HomeAssistant) -> dict[str, Any] | None:
    """Newest published Dawarich release from GitHub, or None if it cannot be read."""
    session = async_get_clientsession(hass)
    try:
        async with session.get(
            RELEASES_URL, headers={"Accept": "application/vnd.github+json"}, timeout=TIMEOUT
        ) as resp:
            if resp.status != 200:
                _LOGGER.debug("Dawarich release check: HTTP %s", resp.status)
                return None
            data = await resp.json()
    except (ClientError, TimeoutError, ValueError) as err:
        _LOGGER.debug("Dawarich release check failed: %s", err)
        return None
    version = clean_version(data.get("tag_name"))
    if not version:
        return None
    return {"version": version, "url": data.get("html_url"), "notes": data.get("body") or ""}


async def async_setup_entry(
    hass: HomeAssistant, entry: DawarichConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Set up the server update entity."""
    async_add_entities([DawarichServerUpdate(entry.runtime_data)])


class DawarichServerUpdate(DawarichEntity, UpdateEntity):
    """Compares the running Dawarich version with the newest release on GitHub."""

    _attr_supported_features = UpdateEntityFeature.RELEASE_NOTES

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "server_update")
        self._release: dict[str, Any] | None = None

    async def async_added_to_hass(self) -> None:
        """Check now and twice a day; only while the entity is enabled."""
        await super().async_added_to_hass()
        self.async_on_remove(async_track_time_interval(self.hass, self._async_check, CHECK_INTERVAL))
        self.hass.async_create_task(self._async_check())

    async def _async_check(self, _now=None) -> None:
        release = await async_fetch_latest_release(self.hass)
        if release is not None:  # keep the last known release when GitHub is not reachable
            self._release = release
            self.async_write_ha_state()

    @property
    def installed_version(self) -> str | None:
        return clean_version(self.coordinator.data.server_version) if self.coordinator.data else None

    @property
    def latest_version(self) -> str | None:
        return self._release["version"] if self._release else None

    @property
    def release_url(self) -> str | None:
        return self._release["url"] if self._release else None

    async def async_release_notes(self) -> str | None:
        return self._release["notes"] if self._release else None
