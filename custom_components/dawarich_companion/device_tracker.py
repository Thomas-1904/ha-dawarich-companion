"""GPS trackers: newest Dawarich point and family members."""

from __future__ import annotations

from typing import Any

from homeassistant.components.device_tracker import SourceType, TrackerEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import DawarichConfigEntry, DawarichCoordinator
from .entity import DawarichEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: DawarichConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Set up the own tracker plus one tracker per family member that shares."""
    coordinator = entry.runtime_data
    async_add_entities([DawarichTracker(coordinator)])
    known: set[str] = set()

    @callback
    def _add_members() -> None:
        new = [m for m in coordinator.data.family or [] if m["user_id"] not in known]
        if new:
            known.update(m["user_id"] for m in new)
            async_add_entities(FamilyTracker(coordinator, m["user_id"], m["name"]) for m in new)

    _add_members()
    entry.async_on_unload(coordinator.async_add_listener(_add_members))


class DawarichTracker(DawarichEntity, TrackerEntity):
    """Location of the newest Dawarich point (disabled by default)."""

    _attr_entity_registry_enabled_default = False
    _attr_source_type = SourceType.GPS

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "location")

    @property
    def latitude(self) -> float | None:
        p = self.coordinator.data.last_point
        return p["latitude"] if p else None

    @property
    def longitude(self) -> float | None:
        p = self.coordinator.data.last_point
        return p["longitude"] if p else None

    @property
    def location_accuracy(self) -> float:
        p = self.coordinator.data.last_point
        return (p and p["accuracy"]) or 0

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        p = self.coordinator.data.last_point
        return {"battery": p["battery"]} if p and p["battery"] is not None else None


class FamilyTracker(DawarichEntity, TrackerEntity):
    """A Dawarich family member who shares their location."""

    _attr_source_type = SourceType.GPS
    _attr_translation_key = "family_member"

    def __init__(self, coordinator: DawarichCoordinator, user_id: str, name: str) -> None:
        super().__init__(coordinator, f"family_{user_id}")
        self._attr_translation_key = "family_member"
        self._attr_translation_placeholders = {"name": name}
        self._user_id = user_id

    def _member(self) -> dict[str, Any] | None:
        for m in self.coordinator.data.family or []:
            if m["user_id"] == self._user_id:
                return m
        return None

    @property
    def available(self) -> bool:
        return super().available and self._member() is not None

    @property
    def latitude(self) -> float | None:
        m = self._member()
        return m["latitude"] if m else None

    @property
    def longitude(self) -> float | None:
        m = self._member()
        return m["longitude"] if m else None

    @property
    def location_accuracy(self) -> float:
        m = self._member()
        return (m and m["accuracy"]) or 0

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        m = self._member()
        if not m:
            return None
        attrs: dict[str, Any] = {}
        if m["timestamp"]:
            attrs["last_seen"] = m["timestamp"].isoformat()
        if m["battery"] is not None:
            attrs["battery"] = m["battery"]
        return attrs or None
