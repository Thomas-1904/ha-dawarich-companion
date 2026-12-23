"""Actions for Dawarich Companion."""

from __future__ import annotations

from datetime import datetime, timedelta
from functools import partial
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.util import dt as dt_util

from .api import DawarichError
from .const import (
    SERVICE_CREATE_NOTE,
    SERVICE_CREATE_PLACE,
    ATTR_CONFIG_ENTRY_ID,
    ATTR_END,
    ATTR_NAME,
    ATTR_START,
    ATTR_STATUS,
    ATTR_VISIT_ID,
    DOMAIN,
    SERVICE_GET_TRACKS,
    SERVICE_GET_DAILY_DISTANCE,
    SERVICE_GET_YEAR,
    SERVICE_INSTALL_SENTENCES,
    SERVICE_GET_VISITS,
    SERVICE_IMPORT_HISTORY,
    SERVICE_SYNC_ZONES,
    SERVICE_REFRESH,
    SERVICE_RENAME_VISIT,
    SERVICE_SET_VISIT_STATUS,
    VISIT_STATUSES,
)
from .coordinator import DawarichCoordinator
from .sentences import async_install_sentences, available_languages
from .parsing import as_float, daily_distance, forward_point, track_km, normalize_flights, normalize_visits, parse_time, overland_feature, thin_positions, visit_to_json


_ENTRY = vol.Optional(ATTR_CONFIG_ENTRY_ID)
_RANGE = {vol.Required(ATTR_START): cv.datetime, vol.Required(ATTR_END): cv.datetime}

SCHEMA_RANGE = vol.Schema({_ENTRY: cv.string, **_RANGE})
SCHEMA_STATUS = vol.Schema(
    {_ENTRY: cv.string, vol.Required(ATTR_VISIT_ID): vol.Coerce(int), vol.Required(ATTR_STATUS): vol.In(VISIT_STATUSES)}
)
SCHEMA_RENAME = vol.Schema(
    {_ENTRY: cv.string, vol.Required(ATTR_VISIT_ID): vol.Coerce(int), vol.Required(ATTR_NAME): cv.string}
)
SCHEMA_PLACE = vol.Schema(
    {
        _ENTRY: cv.string,
        vol.Required(ATTR_NAME): cv.string,
        vol.Required("latitude"): cv.latitude,
        vol.Required("longitude"): cv.longitude,
    }
)
SCHEMA_REFRESH = vol.Schema({_ENTRY: cv.string})
SCHEMA_NOTE = vol.Schema(
    {
        _ENTRY: cv.string,
        vol.Required("title"): cv.string,
        vol.Optional("body"): cv.string,
        vol.Optional("latitude"): cv.latitude,
        vol.Optional("longitude"): cv.longitude,
        vol.Optional("entity_id"): cv.entity_id,
    }
)


SCHEMA_IMPORT = vol.Schema(
    {
        _ENTRY: cv.string,
        vol.Required("entity_id"): cv.entity_ids,
        **_RANGE,
        vol.Optional("min_distance", default=30): vol.All(vol.Coerce(float), vol.Range(min=0, max=1000)),
    }
)
SCHEMA_DAILY = vol.Schema({_ENTRY: cv.string, vol.Optional("year"): vol.All(vol.Coerce(int), vol.Range(min=2000, max=2100))})
SCHEMA_ZONES = vol.Schema({_ENTRY: cv.string, vol.Optional("entity_id"): cv.entity_ids})

MAX_IMPORT_DAYS = 31
BATCH = 500


def _coordinator(hass: HomeAssistant, call: ServiceCall) -> DawarichCoordinator:
    entries = [e for e in hass.config_entries.async_entries(DOMAIN) if e.state is ConfigEntryState.LOADED]
    wanted = call.data.get(ATTR_CONFIG_ENTRY_ID)
    if wanted:
        entries = [e for e in entries if e.entry_id == wanted]
    if not entries:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_entry")
    if len(entries) > 1:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="multiple_entries")
    return entries[0].runtime_data


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        value = value.replace(tzinfo=dt_util.get_default_time_zone())
    return dt_util.as_utc(value)


def _slim_track(feature: dict[str, Any]) -> dict[str, Any]:
    props = feature.get("properties") or {}
    geom = feature.get("geometry") or {}
    return {
        "id": props.get("id"),
        "start": props.get("start_at"),
        "end": props.get("end_at"),
        "distance": as_float(props.get("distance")),
        "distance_km": track_km(props.get("distance")),
        "avg_speed": as_float(props.get("avg_speed")),
        "duration": props.get("duration"),
        "mode": props.get("dominant_mode"),
        "mode_emoji": props.get("dominant_mode_emoji"),
        "coordinates": geom.get("coordinates"),
    }


def _slim_flight(flight: dict[str, Any]) -> dict[str, Any]:
    """A normalized flight in the shape of `_slim_track`, plus the flight details."""
    return {
        "id": flight["id"],
        "start": flight["start"].isoformat(),
        "end": flight["end"].isoformat() if flight["end"] else None,
        "distance": None if flight["km"] is None else round(flight["km"] * 1000),
        "distance_km": flight["km"],
        "avg_speed": flight["avg_speed"],
        "duration": None if flight["duration_min"] is None else flight["duration_min"] * 60,
        "mode": "flying",
        "mode_emoji": flight["emoji"],
        "coordinates": flight["coordinates"],
        "flight": flight["flight"],
    }


def _inside(track: dict[str, Any], windows: list[tuple[Any, Any]]) -> bool:
    """True if a slim track lies completely inside one of the flight windows."""
    start, end = parse_time(track.get("start")), parse_time(track.get("end"))
    if start is None:
        return False
    return any(s <= start and (end or start) <= e for s, e in windows)


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register actions once for the domain."""

    async def get_visits(call: ServiceCall) -> ServiceResponse:
        coordinator = _coordinator(hass, call)
        try:
            raw = await coordinator.client.visits(_aware(call.data[ATTR_START]), _aware(call.data[ATTR_END]))
        except DawarichError as err:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="api_error", translation_placeholders={"error": str(err)}) from err
        return {"visits": [visit_to_json(v) for v in normalize_visits(raw)]}

    async def get_tracks(call: ServiceCall) -> ServiceResponse:
        coordinator = _coordinator(hass, call)
        try:
            raw = await coordinator.client.tracks(_aware(call.data[ATTR_START]), _aware(call.data[ATTR_END]))
        except DawarichError as err:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="api_error", translation_placeholders={"error": str(err)}) from err
        features = (raw or {}).get("features") if isinstance(raw, dict) else None
        tracks = [_slim_track(f) for f in features or [] if isinstance(f, dict)]
        if not (coordinator.data and "flights" in coordinator.data.unsupported):
            try:
                flights = normalize_flights(
                    await coordinator.client.flights(_aware(call.data[ATTR_START]), _aware(call.data[ATTR_END]))
                )
            except DawarichError:
                flights = []
            if flights:
                windows = [(f["start"], f["end"]) for f in flights if f["end"] is not None]
                tracks = [t for t in tracks if not _inside(t, windows)] + [_slim_flight(f) for f in flights]
                tracks.sort(key=lambda t: t["start"] or "")
        return {"tracks": tracks}

    async def set_visit_status(call: ServiceCall) -> None:
        coordinator = _coordinator(hass, call)
        try:
            await coordinator.client.update_visit(call.data[ATTR_VISIT_ID], status=call.data[ATTR_STATUS])
        except DawarichError as err:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="api_error", translation_placeholders={"error": str(err)}) from err
        await coordinator.async_request_refresh()

    async def rename_visit(call: ServiceCall) -> None:
        coordinator = _coordinator(hass, call)
        try:
            await coordinator.client.update_visit(call.data[ATTR_VISIT_ID], name=call.data[ATTR_NAME])
        except DawarichError as err:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="api_error", translation_placeholders={"error": str(err)}) from err
        await coordinator.async_request_refresh()

    async def create_place(call: ServiceCall) -> ServiceResponse:
        coordinator = _coordinator(hass, call)
        try:
            place = await coordinator.client.create_place(call.data[ATTR_NAME], call.data["latitude"], call.data["longitude"])
        except DawarichError as err:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="api_error", translation_placeholders={"error": str(err)}) from err
        await coordinator.async_force_slow_refresh()
        return {"place": place if isinstance(place, dict) else None}

    async def create_note(call: ServiceCall) -> ServiceResponse:
        coordinator = _coordinator(hass, call)
        lat, lon = call.data.get("latitude"), call.data.get("longitude")
        if (lat is None or lon is None) and call.data.get("entity_id"):
            state = hass.states.get(call.data["entity_id"])
            if state is not None:
                lat, lon = state.attributes.get("latitude"), state.attributes.get("longitude")
        if (lat is None or lon is None) and coordinator.data and coordinator.data.last_point:
            lat, lon = coordinator.data.last_point["latitude"], coordinator.data.last_point["longitude"]
        try:
            note = await coordinator.client.create_note(
                call.data["title"], call.data.get("body"), lat, lon, dt_util.utcnow()
            )
        except DawarichError as err:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="api_error", translation_placeholders={"error": str(err)}) from err
        return {"note": note if isinstance(note, dict) else None}

    async def import_history(call: ServiceCall) -> ServiceResponse:
        coordinator = _coordinator(hass, call)
        start, end = _aware(call.data[ATTR_START]), _aware(call.data[ATTR_END])
        if end <= start or end - start > timedelta(days=MAX_IMPORT_DAYS):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="invalid_range", translation_placeholders={"days": str(MAX_IMPORT_DAYS)}
            )
        if "recorder" not in hass.config.components:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_recorder")
        from homeassistant.components.recorder import get_instance, history  # noqa: PLC0415

        entity_ids: list[str] = call.data["entity_id"]
        result = await get_instance(hass).async_add_executor_job(
            partial(
                history.get_significant_states,
                hass,
                start,
                end,
                entity_ids,
                include_start_time_state=False,
                significant_changes_only=False,
                minimal_response=False,
                no_attributes=False,
            )
        )
        features: list[dict[str, Any]] = []
        found = 0
        for entity_id in entity_ids:
            rows = []
            for state in result.get(entity_id, []):
                attrs = getattr(state, "attributes", None) or {}
                lat, lon = as_float(attrs.get("latitude")), as_float(attrs.get("longitude"))
                if lat is not None and lon is not None:
                    point = forward_point(dict(attrs), state.last_updated, state.last_updated)
                    if point is not None:
                        rows.append((point["when"], lat, lon, point))
            found += len(rows)
            for i in thin_positions([(r[0], r[1], r[2]) for r in rows], call.data["min_distance"]):
                when, lat, lon, point = rows[i]
                features.append(
                    overland_feature(
                        lat, lon, when, device_id=entity_id,
                        accuracy=point["accuracy"],
                        altitude=point["altitude"],
                        speed=point["speed"],
                        battery=point["battery"],
                        vertical_accuracy=point["vertical_accuracy"],
                    )
                )
        sent = 0
        try:
            for i in range(0, len(features), BATCH):
                await coordinator.client.send_points(features[i : i + BATCH])
                sent += len(features[i : i + BATCH])
        except DawarichError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="api_error", translation_placeholders={"error": str(err)}
            ) from err
        await coordinator.async_request_refresh()
        return {"positions_found": found, "points_sent": sent}

    async def sync_zones(call: ServiceCall) -> ServiceResponse:
        coordinator = _coordinator(hass, call)
        wanted = call.data.get("entity_id") or hass.states.async_entity_ids("zone")
        try:
            raw = await coordinator.client.areas()
        except DawarichError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="api_error", translation_placeholders={"error": str(err)}
            ) from err
        items = raw.get("areas", raw.get("data", [])) if isinstance(raw, dict) else raw or []
        existing = {str(a.get("name", "")).strip().lower() for a in items if isinstance(a, dict)}
        created: list[str] = []
        skipped: list[str] = []
        for entity_id in wanted:
            state = hass.states.get(entity_id)
            if state is None or not entity_id.startswith("zone."):
                continue
            name = state.name
            lat, lon = as_float(state.attributes.get("latitude")), as_float(state.attributes.get("longitude"))
            radius = as_float(state.attributes.get("radius")) or 100
            if lat is None or lon is None or name.strip().lower() in existing or state.attributes.get("passive"):
                skipped.append(name)
                continue
            try:
                await coordinator.client.create_area(name, lat, lon, radius)
            except DawarichError as err:
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="api_error", translation_placeholders={"error": str(err)}
                ) from err
            created.append(name)
        return {"created": created, "skipped": skipped}

    async def get_daily_distance(call: ServiceCall) -> ServiceResponse:
        coordinator = _coordinator(hass, call)
        today = dt_util.now().date()
        year = call.data.get("year", today.year)
        cached = coordinator.data.insights if coordinator.data else None
        if year == today.year and cached:
            raw = cached
        else:
            try:
                raw = await coordinator.client.insights(year)
            except DawarichError as err:
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="api_error", translation_placeholders={"error": str(err)}
                ) from err
        return daily_distance(raw if isinstance(raw, dict) else None, today.isoformat())

    async def get_year(call: ServiceCall) -> ServiceResponse:
        coordinator = _coordinator(hass, call)
        year = call.data.get("year", dt_util.now().year)
        try:
            return await coordinator.async_year_review(year)
        except DawarichError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="api_error", translation_placeholders={"error": str(err)}
            ) from err

    async def refresh(call: ServiceCall) -> None:
        await _coordinator(hass, call).async_force_slow_refresh()

    hass.services.async_register(DOMAIN, SERVICE_GET_VISITS, get_visits, SCHEMA_RANGE, SupportsResponse.ONLY)
    hass.services.async_register(DOMAIN, SERVICE_GET_TRACKS, get_tracks, SCHEMA_RANGE, SupportsResponse.ONLY)
    hass.services.async_register(DOMAIN, SERVICE_SET_VISIT_STATUS, set_visit_status, SCHEMA_STATUS)
    hass.services.async_register(DOMAIN, SERVICE_RENAME_VISIT, rename_visit, SCHEMA_RENAME)
    hass.services.async_register(DOMAIN, SERVICE_CREATE_PLACE, create_place, SCHEMA_PLACE, SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, SERVICE_CREATE_NOTE, create_note, SCHEMA_NOTE, SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, SERVICE_REFRESH, refresh, SCHEMA_REFRESH)
    hass.services.async_register(DOMAIN, SERVICE_IMPORT_HISTORY, import_history, SCHEMA_IMPORT, SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, SERVICE_GET_YEAR, get_year, SCHEMA_DAILY, SupportsResponse.ONLY)

    async def install_sentences(call: ServiceCall) -> ServiceResponse:
        written = await async_install_sentences(hass, call.data.get("language"))
        return {"files": written}

    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_INSTALL_SENTENCES,
        install_sentences,
        vol.Schema({vol.Optional("language"): vol.All(cv.ensure_list, [vol.In(available_languages())])}),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(DOMAIN, SERVICE_GET_DAILY_DISTANCE, get_daily_distance, SCHEMA_DAILY, SupportsResponse.ONLY)
    hass.services.async_register(DOMAIN, SERVICE_SYNC_ZONES, sync_zones, SCHEMA_ZONES, SupportsResponse.OPTIONAL)
