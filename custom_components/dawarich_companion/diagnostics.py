"""Diagnostics: raw API samples to check response formats."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_KEY, CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .api import DawarichConnectionError, DawarichError
from .coordinator import DawarichConfigEntry
from .parsing import visit_to_json

TO_REDACT = {
    # Account and people
    CONF_API_KEY, CONF_URL, "api_key", "email", "email_initial", "user_id",
    # Positions, also as encoded lines
    "latitude", "longitude", "lat", "lon", "coordinates", "lonlat", "original_geometry", "matched_geometry",
    # Complete answer of the geocoder (address, coordinates, bounding box)
    "geodata",
    # Places and addresses
    "name", "short_name", "display_name", "custom_name", "location_label", "city", "district", "street",
    "housenumber", "postcode", "address", "locality", "note", "in_regions", "inrids",
    # Devices, networks and files
    "tracker_id", "topic", "ssid", "bssid", "external_track_id", "motion_data", "raw_data", "originalFileName",
}


async def _sample(coro: Any) -> Any:
    try:
        data = await coro
    except DawarichConnectionError:
        return {"error": "connection failed"}  # the text names the server
    except DawarichError as err:
        return {"error": str(err)}
    if isinstance(data, list):
        return {"type": "list", "count": len(data), "first": data[:2]}
    return data


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: DawarichConfigEntry) -> dict[str, Any]:
    """Return diagnostics with short raw samples of every endpoint."""
    coordinator = entry.runtime_data
    client = coordinator.client
    now = dt_util.utcnow()
    data = coordinator.data
    raw = {
        "stats": await _sample(client.stats()),
        "latest_point": await _sample(client.latest_point(now - timedelta(days=30), now)),
        "visits_2d": await _sample(client.visits(now - timedelta(days=2), now)),
        "tracks_1d": await _sample(client.tracks(now - timedelta(days=1), now, per_page=2)),
        "places": await _sample(client.places("all")),
        "residency": await _sample(client.residency(dt_util.now().year)),
        "insights": await _sample(client.insights(dt_util.now().year)),
        "family_locations": await _sample(client.family_locations()),
        "photos_1d": await _sample(client.photos(now - timedelta(days=1), now)),
        "points_1h": await _sample(client.points_window(now - timedelta(hours=1), now, per_page=2)),
        "areas": await _sample(client.areas()),
    }
    fwd = coordinator.forwarder
    return async_redact_data(
        {
            "entry": {"data": dict(entry.data), "options": dict(entry.options), "title": "**REDACTED**"},
            "server_version": client.server_version,
            "unsupported": sorted(data.unsupported) if data else None,
            "forwarder": {"entities": fwd.entity_ids, "sent": fwd.sent, "failed": fwd.failed} if fwd else None,
            "tracking_quality": data.quality if data else None,
            "current_place_source": (data.place or {}).get("source") if data else None,
            "tracks_today": len(data.tracks) if data else None,
            "stationary": data.stationary if data else None,
            "upload_delay_min": (data.upload_delay or {}).get("minutes") if data else None,
            "trip": {"active": data.trip is not None, "days": (data.trip or {}).get("days"),
                     "start_known": (data.trip or {}).get("start_known")} if data else None,
            "trips_stored": len(data.trips) if data else None,
            "co2": data.co2 if data else None,
            "visits_normalized": [visit_to_json(v) for v in (data.visits if data else [])][:5],
            "raw": raw,
        },
        TO_REDACT,
    )
