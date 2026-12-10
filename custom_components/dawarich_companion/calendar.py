"""Calendar of Dawarich visits."""

from __future__ import annotations

from datetime import datetime, timedelta
import logging

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import DawarichError
from .coordinator import DawarichConfigEntry
from .entity import DawarichEntity
from .parsing import normalize_visits

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: DawarichConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Set up the visits calendar."""
    async_add_entities([VisitsCalendar(entry.runtime_data)])


def _event(visit: dict) -> CalendarEvent:
    end = visit["end"] or dt_util.utcnow()
    if end <= visit["start"]:
        end = visit["start"] + timedelta(minutes=1)
    description = ", ".join(p for p in (visit["name"], visit["status"]) if p)
    location = ", ".join(p for p in (visit.get("city"), visit.get("country")) if p) or None
    return CalendarEvent(
        start=dt_util.as_local(visit["start"]),
        end=dt_util.as_local(end),
        summary=visit["short_name"] or "Besuch",
        description=description,
        location=location,
        uid=str(visit["id"]) if visit.get("id") is not None else None,
    )


class VisitsCalendar(DawarichEntity, CalendarEntity):
    """Every Dawarich visit as a calendar event."""

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "visits")

    @property
    def event(self) -> CalendarEvent | None:
        visits = [v for v in self.coordinator.data.visits if v["status"] != "declined"]
        if not visits:
            return None
        now = dt_util.utcnow()
        current = [v for v in visits if v["start"] <= now and (v["end"] is None or v["end"] >= now)]
        return _event((current or visits)[-1])

    async def async_get_events(self, hass: HomeAssistant, start_date: datetime, end_date: datetime) -> list[CalendarEvent]:
        try:
            raw = await self.coordinator.client.visits(start_date, end_date)
        except DawarichError as err:
            _LOGGER.warning("Could not load Dawarich visits: %s", err)
            return []
        return [_event(v) for v in normalize_visits(raw) if v["status"] != "declined"]
