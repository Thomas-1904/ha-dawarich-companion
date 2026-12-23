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
LOOK_BACK = timedelta(days=3)


async def async_setup_entry(
    hass: HomeAssistant, entry: DawarichConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Set up the visits calendar."""
    async_add_entities([VisitsCalendar(entry.runtime_data), TripsCalendar(entry.runtime_data)])


def _event(visit: dict, language: str = "en") -> CalendarEvent:
    end = visit["end"] or dt_util.utcnow()
    if end <= visit["start"]:
        end = visit["start"] + timedelta(minutes=1)
    description = ", ".join(p for p in (visit["name"], visit["status"]) if p)
    location = ", ".join(p for p in (visit.get("city"), visit.get("country")) if p) or None
    return CalendarEvent(
        start=dt_util.as_local(visit["start"]),
        end=dt_util.as_local(end),
        summary=visit["short_name"] or ("Besuch" if language.startswith("de") else "Visit"),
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
        return _event((current or visits)[-1], self.coordinator.data.language)

    async def async_get_events(self, hass: HomeAssistant, start_date: datetime, end_date: datetime) -> list[CalendarEvent]:
        try:
            # Dawarich filters by the start of a visit: look back for stays that began earlier (overnight)
            raw = await self.coordinator.client.visits(start_date - LOOK_BACK, end_date)
        except DawarichError as err:
            _LOGGER.warning("Could not load Dawarich visits: %s", err)
            return []
        return [
            _event(v, self.coordinator.data.language)
            for v in normalize_visits(raw)
            if v["status"] != "declined" and (v["end"] is None or v["end"] > start_date)
        ]


def _trip_event(trip: dict, now: datetime) -> CalendarEvent | None:
    start = trip.get("start")
    if start is None:
        return None
    # a trip in progress lasts until the end of today, so the calendar shows it as running
    end = trip.get("end") or dt_util.start_of_local_day(dt_util.as_local(now)) + timedelta(days=1)
    places = ", ".join(c["country"] for c in trip.get("countries") or [] if c.get("country"))
    summary = " ".join(p for p in (trip.get("flag"), trip.get("destination") or trip.get("country")) if p) or "Trip"
    return CalendarEvent(
        start=dt_util.as_local(start),
        end=dt_util.as_local(end if end > start else start + timedelta(minutes=1)),
        summary=summary,
        description=places or None,
        location=trip.get("country"),
        uid=f"trip-{start.isoformat()}",
    )


class TripsCalendar(DawarichEntity, CalendarEntity):
    """Trips away from home (the one in progress and every finished one since installation)."""

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "trips")

    def _events(self) -> list[CalendarEvent]:
        now = dt_util.utcnow()
        trips = list(self.coordinator.data.trips)
        if self.coordinator.data.trip is not None:
            trips.append(self.coordinator.data.trip)
        return [e for e in (_trip_event(t, now) for t in trips) if e]

    @property
    def event(self) -> CalendarEvent | None:
        events = self._events()
        return events[-1] if events else None

    async def async_get_events(self, hass: HomeAssistant, start_date: datetime, end_date: datetime) -> list[CalendarEvent]:
        return [e for e in self._events() if e.start_datetime_local < end_date and e.end_datetime_local > start_date]
