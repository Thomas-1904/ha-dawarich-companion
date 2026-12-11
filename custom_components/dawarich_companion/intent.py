"""Assist intents: ask Home Assistant where you are, how far you went and where you were.

The sentences ship in ``custom_sentences/<language>/dawarich_companion.yaml`` of the
repository; copy them to ``<config>/custom_sentences/<language>/`` to use them.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv, intent
from homeassistant.util import dt as dt_util

from .api import DawarichError
from .const import DOMAIN
from .parsing import as_float, daily_distance, normalize_visits, year_stats

INTENT_WHERE_AM_I = "DawarichWhereAmI"
INTENT_DISTANCE = "DawarichDistance"
INTENT_WHERE_WAS = "DawarichWhereWas"
INTENT_TRIP = "DawarichTrip"

PERIODS = ("today", "yesterday", "week", "month", "year")
DAYS = ("today", "yesterday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")

TEXT: dict[str, dict[str, str]] = {
    "en": {
        "no_entry": "Companion for Dawarich is not set up.",
        "here": "You are at {place}.",
        "near": "You are in {place}.",
        "unknown_place": "I don't know where you are right now.",
        "trip": " You have been travelling for {days} days.",
        "distance": "You covered {km} kilometres {period}.",
        "no_distance": "I have no distance for {period}.",
        "today": "today", "yesterday": "yesterday", "week": "in the last 7 days", "month": "this month", "year": "this year",
        "visits": "On {day} you were at {places}.",
        "no_visits": "I have no visits for {day}.",
        "error": "Dawarich could not be reached.",
        "on_trip": "You have been away for {days} days, now in {place}, {km} kilometres from home.",
        "countries": " Countries on this trip: {countries}.",
        "no_trip": "You are not on a trip.",
        "and": "and",
    },
    "de": {
        "no_entry": "Companion for Dawarich ist nicht eingerichtet.",
        "here": "Du bist gerade bei {place}.",
        "near": "Du bist gerade in {place}.",
        "unknown_place": "Ich weiß gerade nicht, wo du bist.",
        "trip": " Du bist seit {days} Tagen unterwegs.",
        "distance": "Du hast {period} {km} Kilometer zurückgelegt.",
        "no_distance": "Für {period} habe ich keine Strecke.",
        "today": "heute", "yesterday": "gestern", "week": "in den letzten 7 Tagen", "month": "diesen Monat", "year": "dieses Jahr",
        "visits": "{day} warst du bei {places}.",
        "no_visits": "Für {day} habe ich keine Besuche.",
        "error": "Dawarich ist nicht erreichbar.",
        "on_trip": "Du bist seit {days} Tagen unterwegs, gerade in {place}, {km} Kilometer von zu Hause.",
        "countries": " Länder auf dieser Reise: {countries}.",
        "no_trip": "Du bist gerade nicht auf Reisen.",
        "and": "und",
    },
}
DAY_NAMES = {
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "de": ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"],
}


def _t(language: str, key: str, **kw: Any) -> str:
    lang = "de" if (language or "").lower().startswith("de") else "en"
    return TEXT[lang][key].format(**kw)


def _number(value: float, language: str) -> str:
    text = f"{value:,.1f}" if value < 100 else f"{value:,.0f}"
    if (language or "").startswith("de"):
        text = text.replace(",", "X").replace(".", ",").replace("X", ".")
    return text.removesuffix(",0").removesuffix(".0")


def _join(items: list[str], language: str) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + f" {_t(language, 'and')} " + items[-1]


def resolve_day(value: str, today: date) -> date:
    """today / yesterday / a weekday name (the most recent one before today)."""
    if value == "yesterday":
        return today - timedelta(days=1)
    if value in DAYS[2:]:
        back = (today.weekday() - DAYS[2:].index(value)) % 7 or 7
        return today - timedelta(days=back)
    return today


def distance_for(period: str, data: Any, now: datetime) -> float | None:
    """Kilometres for a period from the coordinator data."""
    if period == "today":
        start = dt_util.start_of_local_day(now)
        return round(sum(t["km"] or 0 for t in data.tracks if t["start"] >= start), 1)
    if period == "year":
        return as_float((year_stats(data.stats, now.year) or {}).get("totalDistanceKm"))
    days = daily_distance(data.insights, now.date().isoformat())["days"] if data.insights else {}
    if not days:
        return None
    if period == "yesterday":
        return days.get((now.date() - timedelta(days=1)).isoformat(), 0.0)
    if period == "week":
        keys = {(now.date() - timedelta(days=i)).isoformat() for i in range(7)}
        return round(sum(v for k, v in days.items() if k in keys), 1)
    return round(sum(v for k, v in days.items() if k.startswith(now.date().isoformat()[:7])), 1)


def _coordinator(hass: HomeAssistant) -> Any:
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            return entry.runtime_data
    return None


class _Base(intent.IntentHandler):
    """Shared helpers."""

    def _reply(self, intent_obj: intent.Intent, text: str) -> intent.IntentResponse:
        response = intent_obj.create_response()
        response.async_set_speech(text)
        return response


class WhereAmIHandler(_Base):
    intent_type = INTENT_WHERE_AM_I
    description = "Where am I according to Dawarich"

    async def async_handle(self, intent_obj: intent.Intent) -> intent.IntentResponse:
        lang = intent_obj.language
        coord = _coordinator(intent_obj.hass)
        if coord is None or coord.data is None:
            return self._reply(intent_obj, _t(lang, "no_entry"))
        data = coord.data
        point = data.last_point or {}
        if data.place:
            text = _t(lang, "here", place=data.place["full_name"])
        elif point.get("city") or point.get("country"):
            text = _t(lang, "near", place=", ".join(p for p in (point.get("city"), point.get("country")) if p))
        else:
            text = _t(lang, "unknown_place")
        if data.trip and data.trip.get("days"):
            text += _t(lang, "trip", days=data.trip["days"])
        return self._reply(intent_obj, text)


class DistanceHandler(_Base):
    intent_type = INTENT_DISTANCE
    description = "Distance covered today, yesterday, this week, month or year"
    slot_schema = {vol.Optional("period"): cv.string}

    async def async_handle(self, intent_obj: intent.Intent) -> intent.IntentResponse:
        lang = intent_obj.language
        coord = _coordinator(intent_obj.hass)
        if coord is None or coord.data is None:
            return self._reply(intent_obj, _t(lang, "no_entry"))
        period = (intent_obj.slots.get("period") or {}).get("value") or "today"
        if period not in PERIODS:
            period = "today"
        km = distance_for(period, coord.data, dt_util.now())
        label = _t(lang, period)
        if km is None:
            return self._reply(intent_obj, _t(lang, "no_distance", period=label))
        return self._reply(intent_obj, _t(lang, "distance", km=_number(km, lang), period=label))


class WhereWasHandler(_Base):
    intent_type = INTENT_WHERE_WAS
    description = "Places visited on a day"
    slot_schema = {vol.Optional("day"): cv.string}

    async def async_handle(self, intent_obj: intent.Intent) -> intent.IntentResponse:
        lang = intent_obj.language
        coord = _coordinator(intent_obj.hass)
        if coord is None:
            return self._reply(intent_obj, _t(lang, "no_entry"))
        value = (intent_obj.slots.get("day") or {}).get("value") or "today"
        day = resolve_day(value if value in DAYS else "today", dt_util.now().date())
        start = dt_util.start_of_local_day(day)
        try:
            raw = await coord.client.visits(start, start + timedelta(days=1))
        except DawarichError:
            return self._reply(intent_obj, _t(lang, "error"))
        names: list[str] = []
        for v in normalize_visits(raw):
            name = v.get("short_name") or v.get("name")
            if v.get("status") != "declined" and name and name not in names:
                names.append(name)
        label = _t(lang, value) if value in ("today", "yesterday") else DAY_NAMES["de" if lang.startswith("de") else "en"][day.weekday()]
        if lang.startswith("de") and value not in ("today", "yesterday"):
            label = "Am " + label
        if not names:
            return self._reply(intent_obj, _t(lang, "no_visits", day=label))
        return self._reply(intent_obj, _t(lang, "visits", day=label[:1].upper() + label[1:], places=_join(names[:6], lang)))


class TripHandler(_Base):
    intent_type = INTENT_TRIP
    description = "The trip in progress"

    async def async_handle(self, intent_obj: intent.Intent) -> intent.IntentResponse:
        lang = intent_obj.language
        coord = _coordinator(intent_obj.hass)
        if coord is None or coord.data is None:
            return self._reply(intent_obj, _t(lang, "no_entry"))
        trip = coord.data.trip
        if not trip:
            return self._reply(intent_obj, _t(lang, "no_trip"))
        point = coord.data.last_point or {}
        text = _t(
            lang,
            "on_trip",
            days=trip.get("days") or 1,
            place=point.get("city") or trip.get("destination") or trip.get("country") or "?",
            km=_number(trip.get("km_from_home") or 0, lang),
        )
        countries = [c["country"] for c in trip.get("countries") or [] if c.get("country")]
        if len(countries) > 1:
            text += _t(lang, "countries", countries=_join(countries, lang))
        return self._reply(intent_obj, text)


async def async_setup_intents(hass: HomeAssistant) -> None:
    """Register the intent handlers – called by Home Assistant's intent integration (intent platform)."""
    for handler in (WhereAmIHandler(), DistanceHandler(), WhereWasHandler(), TripHandler()):
        intent.async_register(hass, handler)
