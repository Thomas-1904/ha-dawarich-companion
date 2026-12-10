"""Latest photo (Immich / Photoprism via Dawarich) as an image entity."""

from __future__ import annotations

from datetime import datetime
import logging
from typing import Any

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import DawarichError
from .coordinator import DawarichConfigEntry, DawarichCoordinator
from .entity import DawarichEntity

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: DawarichConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Set up the photo entity."""
    async_add_entities([LatestPhoto(hass, entry.runtime_data)])


class LatestPhoto(DawarichEntity, ImageEntity):
    """Newest photo Dawarich knows about (last 7 days)."""

    _attr_content_type = "image/jpeg"

    def __init__(self, hass: HomeAssistant, coordinator: DawarichCoordinator) -> None:
        DawarichEntity.__init__(self, coordinator, "latest_photo")
        ImageEntity.__init__(self, hass)
        self._photo_id: str | None = None
        self._cache: bytes | None = None
        self._sync()

    @property
    def available(self) -> bool:
        return super().available and bool(self.coordinator.data.photos)

    def _newest(self) -> dict[str, Any] | None:
        photos = self.coordinator.data.photos or []
        return photos[0] if photos else None

    def _sync(self) -> None:
        photo = self._newest()
        pid = photo["id"] if photo else None
        if pid != self._photo_id:
            self._photo_id = pid
            self._cache = None
            self._attr_image_last_updated = (photo and photo["taken"]) or dt_util.utcnow()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._sync()
        super()._handle_coordinator_update()

    async def async_image(self) -> bytes | None:
        photo = self._newest()
        if not photo:
            return None
        if self._cache is None:
            try:
                self._cache = await self.coordinator.client.photo_thumbnail(photo["id"], photo["source"])
            except DawarichError as err:
                _LOGGER.debug("Photo thumbnail failed: %s", err)
                return None
        return self._cache

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        photo = self._newest()
        if not photo:
            return None
        today = dt_util.start_of_local_day()
        photos = self.coordinator.data.photos or []
        taken: datetime | None = photo["taken"]
        return {
            "taken": taken.isoformat() if taken else None,
            "city": photo["city"],
            "country": photo["country"],
            "source": photo["source"],
            "photos_today": sum(1 for p in photos if p["taken"] and p["taken"] >= today),
            "photos_7_days": len(photos),
        }
