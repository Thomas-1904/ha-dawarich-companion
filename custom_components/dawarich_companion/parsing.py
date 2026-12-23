"""Pure helpers that turn Dawarich API payloads into values.

This module has no Home Assistant imports so it can be unit tested in isolation.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import math
import re
from typing import Any

from .countries import country_code, country_name, flag

MONTHS = (
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
)


def as_float(value: Any) -> float | None:
    """Return value as float or None."""
    try:
        if value is None or value == "":
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def as_int(value: Any) -> int | None:
    """Return value as int or None."""
    number = as_float(value)
    return None if number is None else int(round(number))


def parse_time(value: Any) -> datetime | None:
    """Parse an ISO string or unix timestamp (seconds or milliseconds) to aware UTC."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)) or (isinstance(value, str) and value.isdigit()):
        number = float(value)
        if number > 1e12:  # milliseconds
            number /= 1000
        return datetime.fromtimestamp(number, tz=timezone.utc)
    if isinstance(value, str):
        text = value.strip().replace("Z", "+00:00")
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    return None


def year_stats(stats: dict[str, Any] | None, year: int) -> dict[str, Any] | None:
    """Return the yearlyStats entry for a year."""
    if not stats:
        return None
    for item in stats.get("yearlyStats") or []:
        if as_int(item.get("year")) == year:
            return item
    return None


def month_distance(stats: dict[str, Any] | None, year: int, month: int) -> float | None:
    """Return the distance in km for a given month (1-12)."""
    item = year_stats(stats, year)
    if not item:
        return None
    monthly = item.get("monthlyDistanceKm") or {}
    return as_float(monthly.get(MONTHS[month - 1]))


def short_name(name: str | None) -> str | None:
    """Return the part of a geocoded name before the first comma.

    "100 Montaditos, Calle del Principe, 18, Madrid" -> "100 Montaditos"
    """
    if not name:
        return None
    first = name.split(",")[0].strip()
    return first or name.strip()


def normalize_visit(raw: dict[str, Any]) -> dict[str, Any] | None:
    """Normalize a visit object from /api/v1/visits."""
    start = parse_time(raw.get("started_at"))
    if start is None:
        return None
    end = parse_time(raw.get("ended_at"))
    place = raw.get("place") or {}
    # without a place Dawarich gives the centre of the recorded points
    spot = place if place.get("latitude") is not None else (raw.get("center") or {})
    name = raw.get("display_name") or raw.get("custom_name") or raw.get("name") or place.get("name")
    duration = as_float(raw.get("duration"))
    if duration is None and end is not None:
        duration = (end - start).total_seconds() / 60
    return {
        "id": raw.get("id"),
        "name": name,
        "short_name": short_name(name),
        "status": raw.get("status"),
        "start": start,
        "end": end,
        "duration_min": None if duration is None else round(duration),
        "latitude": as_float(spot.get("latitude")),
        "longitude": as_float(spot.get("longitude")),
        "city": place.get("city"),
        "country": place.get("country"),
        "place_id": place.get("id"),
    }


def normalize_visits(raw: Any) -> list[dict[str, Any]]:
    """Normalize a visits response (list or {"visits": [...]}) sorted by start."""
    items = raw.get("visits", raw.get("data", [])) if isinstance(raw, dict) else raw
    visits = [v for v in (normalize_visit(x) for x in (items or []) if isinstance(x, dict)) if v]
    visits.sort(key=lambda v: v["start"])
    return visits


def visit_to_json(visit: dict[str, Any]) -> dict[str, Any]:
    """Return a JSON-serialisable copy of a normalized visit."""
    out = dict(visit)
    for key in ("start", "end"):
        if isinstance(out.get(key), datetime):
            out[key] = out[key].isoformat()
    return out


def normalize_point(raw: dict[str, Any] | None) -> dict[str, Any] | None:
    """Normalize a point object from /api/v1/points."""
    if not raw:
        return None
    ts = parse_time(raw.get("timestamp"))
    if ts is None:
        return None
    geodata = raw.get("geodata") if isinstance(raw.get("geodata"), dict) else {}
    geo = geodata.get("properties") if isinstance(geodata.get("properties"), dict) else {}
    return {
        "timestamp": ts,
        "latitude": as_float(raw.get("latitude")),
        "longitude": as_float(raw.get("longitude")),
        "accuracy": as_float(raw.get("accuracy")),
        "altitude": as_float(raw.get("altitude")),
        "velocity": as_float(raw.get("velocity")),
        "battery": as_int(raw.get("battery")),
        "battery_status": raw.get("battery_status"),
        "city": _first(raw, "city") or _first(geo, "city", "town", "village", "district"),
        "country": _first(raw, "country", "country_name") or _first(geo, "country"),
        "country_code": (_first(geo, "countrycode") or country_code(_first(raw, "country", "country_name") or _first(geo, "country")) or "").upper() or None,
        "tracker_id": raw.get("tracker_id"),
    }


def _first(d: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if d.get(key) not in (None, ""):
            return d[key]
    return None


def normalize_family(raw: Any) -> list[dict[str, Any]]:
    """Normalize /families/locations into members with a position.

    The schema is only loosely documented, so several common key names are accepted.
    """
    items = raw.get("locations", raw.get("data", [])) if isinstance(raw, dict) else raw
    out: list[dict[str, Any]] = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        loc = item.get("location") if isinstance(item.get("location"), dict) else item
        lat = as_float(_first(loc, "latitude", "lat"))
        lon = as_float(_first(loc, "longitude", "lon", "lng"))
        uid = _first(item, "user_id", "id", "email")
        if lat is None or lon is None or uid is None:
            continue
        out.append(
            {
                "user_id": str(uid),
                "name": _first(item, "name", "email", "email_initial") or f"Member {uid}",
                "latitude": lat,
                "longitude": lon,
                "accuracy": as_float(_first(loc, "accuracy", "acc")),
                "battery": as_int(_first(loc, "battery", "batt", "battery_level")),
                "timestamp": parse_time(_first(loc, "timestamp", "recorded_at", "updated_at", "tst")),
            }
        )
    return out


def normalize_photos(raw: Any) -> list[dict[str, Any]]:
    """Normalize /photos, newest first."""
    items = raw.get("photos", raw.get("data", [])) if isinstance(raw, dict) else raw
    out = []
    for p in items or []:
        if not isinstance(p, dict) or p.get("id") is None:
            continue
        out.append(
            {
                "id": str(p["id"]),
                "source": p.get("source") or "immich",
                # localDateTime is local time that Immich labels as UTC; capturedAt is the real moment
                "taken": parse_time(p.get("capturedAt")) or parse_time(p.get("localDateTime")),
                "city": p.get("city"),
                "country": p.get("country"),
                "file": p.get("originalFileName"),
            }
        )
    out.sort(key=lambda p: p["taken"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    return out


def overland_feature(
    lat: float, lon: float, when: datetime, device_id: str, accuracy: float | None = None,
    altitude: float | None = None, speed: float | None = None, battery: int | None = None,
    vertical_accuracy: float | None = None,
) -> dict[str, Any]:
    """Build one GeoJSON feature in the Overland format accepted by /api/v1/points."""
    props: dict[str, Any] = {"timestamp": when.astimezone(timezone.utc).isoformat(), "device_id": device_id}
    if accuracy is not None:
        props["horizontal_accuracy"] = accuracy
    if vertical_accuracy is not None:
        props["vertical_accuracy"] = vertical_accuracy
    if altitude is not None:
        props["altitude"] = altitude
    if speed is not None:
        props["speed"] = speed
    if battery is not None:
        props["battery_level"] = round(battery / 100, 2)
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]}, "properties": props}


def residency_top(residency: dict[str, Any] | None, language: str = "en") -> tuple[str | None, list[dict[str, Any]]]:
    """Return (country with most days, list of {country, code, flag, days}).

    Entries for the same country in different languages ("Germany" / "Deutschland") are merged.
    """
    if not residency:
        return None, []
    merged: dict[str, dict[str, Any]] = {}
    for c in residency.get("countries") or []:
        if not isinstance(c, dict):
            continue
        raw_name = c.get("country_name")
        code = (c.get("country_code") or c.get("iso_a2") or country_code(raw_name) or "").upper() or None
        key = code or str(raw_name)
        row = merged.setdefault(
            key,
            {"country": country_name(code, language, raw_name) if code else raw_name, "code": code, "flag": flag(code), "days": 0},
        )
        row["days"] += as_int(c.get("days")) or 0
    countries = sorted(merged.values(), key=lambda c: c["days"], reverse=True)
    return (countries[0]["country"] if countries else None), countries


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in metres."""
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def track_km(value: Any) -> float | None:
    """Track distance in km (Dawarich reports tracks in metres)."""
    v = as_float(value)
    return None if v is None else round(v / 1000, 2)


def normalize_tracks(raw: Any) -> list[dict[str, Any]]:
    """Normalize /tracks (GeoJSON FeatureCollection or list), sorted by start."""
    if isinstance(raw, dict):
        items = raw.get("features") or raw.get("tracks") or raw.get("data") or []
    else:
        items = raw or []
    out: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        p = item.get("properties") if isinstance(item.get("properties"), dict) else item
        start = parse_time(p.get("start_at"))
        end = parse_time(p.get("end_at"))
        if start is None:
            continue
        duration = as_float(p.get("duration"))  # seconds
        if duration is not None:
            duration = duration / 60
        if duration is None and end is not None:
            duration = (end - start).total_seconds() / 60
        out.append(
            {
                "id": item.get("id", p.get("id")),
                "start": start,
                "end": end,
                "km": track_km(p.get("distance")),
                "duration_min": None if duration is None else round(duration),
                "avg_speed": as_float(p.get("avg_speed")),
                "mode": p.get("dominant_mode"),
                "emoji": p.get("dominant_mode_emoji"),
            }
        )
    out.sort(key=lambda t: t["start"])
    return out


FLIGHT_ARC_STEPS = 32


def great_circle(a: list[float], b: list[float], steps: int = FLIGHT_ARC_STEPS) -> list[list[float]]:
    """Points along the shortest path over the globe between two [lon, lat] pairs."""
    lon1, lat1, lon2, lat2 = (math.radians(v) for v in (a[0], a[1], b[0], b[1]))
    d = 2 * math.asin(
        math.sqrt(math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    )
    if d < 1e-9:
        return [list(a), list(b)]
    out: list[list[float]] = []
    for i in range(steps + 1):
        f = i / steps
        k1 = math.sin((1 - f) * d) / math.sin(d)
        k2 = math.sin(f * d) / math.sin(d)
        x = k1 * math.cos(lat1) * math.cos(lon1) + k2 * math.cos(lat2) * math.cos(lon2)
        y = k1 * math.cos(lat1) * math.sin(lon1) + k2 * math.cos(lat2) * math.sin(lon2)
        z = k1 * math.sin(lat1) + k2 * math.sin(lat2)
        out.append([round(math.degrees(math.atan2(y, x)), 5), round(math.degrees(math.atan2(z, math.hypot(x, y))), 5)])
    return out


_AIRPORT_NOISE = re.compile(
    r"\s*(\b(international|intl\.?|regional|municipal)\b|\bair(port|field)\b|\bflughafen\b|\baeropuerto\b|\baéroport\b|\baeroporto\b|\bluchthaven\b)\s*",
    re.IGNORECASE,
)


def airport_short(name: Any) -> str | None:
    """A readable airport name: "Hurghada International Airport" -> "Hurghada"."""
    if not name:
        return None
    short = _AIRPORT_NOISE.sub(" ", str(name)).strip(" -–,/")
    short = re.sub(r"\s{2,}", " ", short)
    return short or str(name)


def normalize_flights(raw: Any) -> list[dict[str, Any]]:
    """Normalize /flights (AirTrail flights in Dawarich) into the track shape, mode "flying", sorted by start.

    A flight without a departure time starts at midnight UTC of its flight date.
    """
    items = (raw.get("features") or []) if isinstance(raw, dict) else (raw or [])
    out: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        p = item.get("properties") if isinstance(item.get("properties"), dict) else item
        start = parse_time(p.get("departure_time")) or parse_time(f"{p['flight_date']}T00:00:00+00:00" if p.get("flight_date") else None)
        if start is None:
            continue
        end = parse_time(p.get("arrival_time"))
        if end is not None and end <= start:
            end = None
        km = as_float(p.get("distance_km"))
        duration = None if end is None else (end - start).total_seconds() / 60
        coords = (item.get("geometry") or {}).get("coordinates") or []
        if len(coords) == 2 and all(isinstance(c, (list, tuple)) and len(c) >= 2 for c in coords):
            coords = great_circle(list(coords[0][:2]), list(coords[1][:2]))
        out.append(
            {
                "id": f"flight-{p.get('id')}",
                "start": start,
                "end": end,
                "km": None if km is None else round(km, 2),
                "duration_min": None if duration is None else round(duration),
                "avg_speed": None if not km or not duration else round(km / (duration / 60), 1),
                "mode": "flying",
                "emoji": "✈️",
                "flight": {
                    "from": p.get("from_code"),
                    "to": p.get("to_code"),
                    "from_name": p.get("from_name"),
                    "to_name": p.get("to_name"),
                    "airline": p.get("airline_name"),
                    "number": p.get("flight_number"),
                },
                "coordinates": coords,
            }
        )
    out.sort(key=lambda t: t["start"])
    return out


def merge_flights(tracks: list[dict[str, Any]], flights: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Tracks plus flights, sorted by start. Tracks recorded inside a flight are dropped (no double count)."""
    if not flights:
        return tracks
    windows = [(f["start"], f["end"]) for f in flights if f["end"] is not None]
    kept = [
        t
        for t in tracks
        if not any(s <= t["start"] and (t["end"] or t["start"]) <= e for s, e in windows)
    ]
    return sorted(kept + flights, key=lambda t: t["start"])


def merge_trip(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    """Trip summary built from the newest points only, completed with what an earlier one already knew."""
    out = dict(new)
    seen = {c["code"] for c in old.get("countries") or []}
    out["countries"] = [*(old.get("countries") or []), *(c for c in new.get("countries") or [] if c["code"] not in seen)]
    out["cities"] = list(dict.fromkeys([*(old.get("cities") or []), *(new.get("cities") or [])]))[:30]
    if (old.get("farthest_km") or 0) > (new.get("farthest_km") or 0):
        for key in ("farthest_km", "destination", "country", "country_code", "flag"):
            out[key] = old.get(key)
    return out


def point_times(raw: Any) -> list[datetime]:
    """Timestamps of a /points response, sorted ascending."""
    items = raw.get("points", raw.get("data", [])) if isinstance(raw, dict) else raw
    times = [t for t in (parse_time(p.get("timestamp")) for p in items or [] if isinstance(p, dict)) if t]
    times.sort()
    return times


def _uncovered_minutes(a: datetime, b: datetime, covered: list[tuple[datetime, datetime]]) -> float:
    """Minutes of [a, b] not inside any covered interval (e.g. a stay at a known place)."""
    total = (b - a).total_seconds()
    cursor = a
    for start, end in sorted(covered):
        start, end = max(start, cursor), min(end, b)
        if end > start:
            total -= (end - start).total_seconds()
            cursor = end
    return max(total, 0) / 60


def stationary_check(
    last_point: dict[str, Any] | None,
    now: datetime,
    stale_hours: float,
    radius_m: float,
    presence: dict[str, Any] | None = None,
    visits: list[dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    """Is the user still where the last Dawarich point was?

    A tracking app with a distance filter sends nothing while the phone does not move, so a
    long gap alone does not mean tracking stopped. Evidence, strongest first:
    - ``presence``: a fresh Home Assistant position (``latitude``, ``longitude``, optional
      ``accuracy`` in m, ``updated``) within ``radius_m`` (+ accuracy) of the last point;
    - a Dawarich visit that started before the last point and is still open or ends with
      it (Dawarich closes a visit at the newest point, so a phone lying still leaves the
      visit "ended" at the last point).
    A fresh presence far away from the last point overrules the visit (the app stopped
    while the user moved on). Visit evidence alone expires 24 hours after the last point,
    so a tracking app that died at a visit still raises the alarm. Returns ``{"source", "distance_m"}`` or None.
    """
    if not last_point or last_point.get("latitude") is None or last_point.get("longitude") is None:
        return None
    if presence and presence.get("latitude") is not None and presence.get("longitude") is not None:
        updated = presence.get("updated")
        if updated is not None and now - updated <= timedelta(hours=stale_hours):
            dist = distance_m(last_point["latitude"], last_point["longitude"], presence["latitude"], presence["longitude"])
            if dist <= radius_m + (as_float(presence.get("accuracy")) or 0):
                return {"source": "entity", "distance_m": round(dist)}
            return None
    if now - last_point["timestamp"] > timedelta(hours=24):
        return None
    for v in visits or []:
        if v.get("status") == "declined" or v.get("start") is None:
            continue
        end = v.get("end")
        if end is not None and end < last_point["timestamp"] - timedelta(minutes=5):
            continue
        if v["start"] <= last_point["timestamp"]:
            return {"source": "visit", "distance_m": None}
    return None


def tracking_quality(
    times: list[datetime],
    now: datetime,
    stale_hours: float,
    covered: list[tuple[datetime, datetime]] | None = None,
    stationary: bool = False,
) -> dict[str, Any]:
    """Rate the last 24 hours of tracking: good, patchy, stationary or off.

    Gaps while the user stayed at a detected visit do not count – a phone that does not
    move sends few points on purpose. ``stationary`` turns an otherwise "off" rating into
    "stationary" when the user is known to still be at the last point.
    """
    since = now - timedelta(hours=24)
    window = sorted(t for t in times if since <= t <= now)
    edges = [since, *window, now]
    spans = covered or []
    gap = max(_uncovered_minutes(a, b, spans) for a, b in zip(edges, edges[1:]))
    if not window or (now - window[-1]) > timedelta(hours=stale_hours):
        quality = "stationary" if stationary else "off"
    elif gap > 240:
        quality = "patchy"
    else:
        quality = "good"
    return {"points": len(window), "largest_gap_min": round(gap), "quality": quality}


def normalize_places(raw: Any) -> list[dict[str, Any]]:
    """Places with a position, tolerant to key names."""
    items = raw.get("places", raw.get("data", [])) if isinstance(raw, dict) else raw
    out = []
    for p in items or []:
        if not isinstance(p, dict):
            continue
        lat = as_float(_first(p, "latitude", "lat"))
        lon = as_float(_first(p, "longitude", "lon", "lng"))
        if lat is None or lon is None:
            continue
        out.append({"id": p.get("id"), "name": p.get("name"), "latitude": lat, "longitude": lon})
    return out


GENERIC_PLACE_NAMES = {"unknown", "searched address", "unbekannt"}


def current_place(
    visits: list[dict[str, Any]],
    point: dict[str, Any] | None,
    places: list[dict[str, Any]],
    radius: float,
) -> dict[str, Any] | None:
    """Where the user is right now: an open visit, else the nearest known place within radius."""
    ref = point["timestamp"] if point else None
    for v in reversed(visits):
        if v["status"] == "declined" or not v["name"]:
            continue
        if v["end"] is None or (ref is not None and v["end"] >= ref - timedelta(minutes=10)):
            return {"name": v["short_name"] or v["name"], "full_name": v["name"], "source": "visit",
                    "since": v["start"], "place_id": v["place_id"], "distance_m": None}
        break
    if not point or point.get("latitude") is None or point.get("longitude") is None:
        return None
    best = None
    for p in places:
        if not p["name"] or p["name"].strip().lower() in GENERIC_PLACE_NAMES:
            continue
        d = distance_m(point["latitude"], point["longitude"], p["latitude"], p["longitude"])
        if d <= radius and (best is None or d < best[0]):
            best = (d, p)
    if best is None:
        return None
    return {"name": short_name(best[1]["name"]), "full_name": best[1]["name"], "source": "place",
            "since": None, "place_id": best[1]["id"], "distance_m": round(best[0])}


def thin_positions(
    rows: list[tuple[datetime, float, float]], min_distance: float, heartbeat: timedelta = timedelta(minutes=15)
) -> list[int]:
    """Indexes of positions worth sending: moved >= min_distance or heartbeat elapsed."""
    keep: list[int] = []
    last: tuple[datetime, float, float] | None = None
    for i, (when, lat, lon) in enumerate(rows):
        if last is None or distance_m(last[1], last[2], lat, lon) >= min_distance or when - last[0] >= heartbeat:
            keep.append(i)
            last = (when, lat, lon)
    return keep


def daily_distance(insights: dict[str, Any] | None, until: str | None = None) -> dict[str, Any]:
    """Distance per day (km) from /insights activityHeatmap.dailyData (metres), up to `until` (YYYY-MM-DD)."""
    heat = (insights or {}).get("activityHeatmap") or {}
    raw = heat.get("dailyData") or {}
    days: dict[str, float] = {}
    months: dict[str, float] = {}
    for day in sorted(raw):
        if until and day > until:
            continue
        km = round((as_float(raw[day]) or 0) / 1000, 1)
        days[day] = km
        months[day[:7]] = round(months.get(day[:7], 0) + km, 1)
    return {
        "year": (insights or {}).get("year"),
        "unit": "km",
        "days": days,
        "months": months,
        "total_km": round(sum(days.values()), 1),
        "active_days": sum(1 for v in days.values() if v > 0),
        "current_streak": as_int(heat.get("currentStreak")),
        "longest_streak": as_int(heat.get("longestStreak")),
    }


def years_summary(stats: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Every year with data: km, countries, cities (newest first)."""
    out = []
    for item in (stats or {}).get("yearlyStats") or []:
        year = as_int(item.get("year"))
        if year is None:
            continue
        out.append(
            {
                "year": year,
                "km": as_float(item.get("totalDistanceKm")) or 0,
                "countries": as_int(item.get("totalCountriesVisited")) or 0,
                "cities": as_int(item.get("totalCitiesVisited")) or 0,
            }
        )
    out.sort(key=lambda y: y["year"], reverse=True)
    return out


def all_time_records(stats: dict[str, Any] | None) -> dict[str, Any] | None:
    """Best year by distance, countries and cities, and the busiest month ever."""
    years = years_summary(stats)
    if not years:
        return None
    best_month = None
    for item in (stats or {}).get("yearlyStats") or []:
        for idx, name in enumerate(MONTHS):
            km = as_float((item.get("monthlyDistanceKm") or {}).get(name))
            if km and (best_month is None or km > best_month["km"]):
                best_month = {"year": as_int(item.get("year")), "month": idx + 1, "km": km}
    pick = lambda key: max(years, key=lambda y: y[key])  # noqa: E731
    return {
        "most_km": {"year": pick("km")["year"], "km": pick("km")["km"]},
        "most_countries": {"year": pick("countries")["year"], "countries": pick("countries")["countries"]},
        "most_cities": {"year": pick("cities")["year"], "cities": pick("cities")["cities"]},
        "busiest_month": best_month,
        "years_tracked": len([y for y in years if y["km"] > 0]),
    }


def year_review(
    year: int,
    stats: dict[str, Any] | None,
    digest: dict[str, Any] | None,
    residency: dict[str, Any] | None,
    insights: dict[str, Any] | None,
    language: str,
    until: str | None,
    flights: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Everything about one year in one response (for cards and automations)."""
    ys = year_stats(stats, year) or {}
    monthly = ys.get("monthlyDistanceKm") or {}
    daily = daily_distance(insights, until)
    _, countries = residency_top(residency, language)
    dg = digest or {}
    days = daily["days"]
    farthest = max(days.items(), key=lambda kv: kv[1]) if days else None
    months_km = [as_float(monthly.get(m)) or 0 for m in MONTHS]
    busiest = max(range(12), key=lambda i: months_km[i]) if any(months_km) else None
    first = dg.get("firstTimeVisits") or {}
    return {
        "year": year,
        "km": as_float(ys.get("totalDistanceKm")),
        "countries": as_int(ys.get("totalCountriesVisited")),
        "cities": as_int(ys.get("totalCitiesVisited")),
        "monthly_km": months_km,
        "days": days,
        "active_days": daily["active_days"],
        "longest_streak": daily["longest_streak"],
        "country_days": countries,
        "first_time": {
            "countries": [
                {"country": country_name(country_code(c), language, c), "code": country_code(c), "flag": flag(country_code(c))}
                for c in first.get("countries") or []
            ],
            "cities": list(first.get("cities") or []),
        },
        "top_cities": [
            {"name": c.get("name"), "minutes": as_int(c.get("minutes"))}
            for c in ((dg.get("timeSpentByLocation") or {}).get("cities") or [])[:8]
        ],
        "travel_modes": {
            k: as_int((v or {}).get("duration"))
            for k, v in (((dg.get("travelPatterns") or {}).get("activityBreakdown")) or {}).items()
            if k != "stationary"
        },
        "co2": co2_estimate(((dg.get("travelPatterns") or {}).get("activityBreakdown")) or None, flights),
        "flights": [
            {
                "date": f["start"].date().isoformat(),
                "from": f["flight"]["from"],
                "to": f["flight"]["to"],
                "from_name": airport_short(f["flight"]["from_name"]),
                "to_name": airport_short(f["flight"]["to_name"]),
                "number": f["flight"]["number"],
                "airline": f["flight"]["airline"],
                "km": f["km"],
            }
            for f in flights or []
        ],
        "time_of_day": (dg.get("travelPatterns") or {}).get("timeOfDay"),
        "year_over_year": dg.get("yearOverYear"),
        "records": {
            "farthest_day": {"date": farthest[0], "km": farthest[1]} if farthest and farthest[1] > 0 else None,
            "busiest_month": {"month": busiest + 1, "km": months_km[busiest]} if busiest is not None else None,
            "longest_streak": daily["longest_streak"],
        },
    }


def on_this_day(per_year: dict[int, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """Places visited on today's date in earlier years (newest first)."""
    out = []
    for year in sorted(per_year, reverse=True):
        visits = [v for v in per_year[year] if v.get("status") != "declined" and (v.get("short_name") or v.get("name"))]
        if not visits:
            continue
        visits.sort(key=lambda v: v.get("duration_min") or 0, reverse=True)
        names: list[str] = []
        for v in visits:
            n = v.get("short_name") or v.get("name")
            if n not in names and n.strip().lower() not in GENERIC_PLACE_NAMES:
                names.append(n)
        if names:
            out.append({"year": year, "place": names[0], "places": names[:5], "city": visits[0].get("city")})
    return out


# --- trips ----------------------------------------------------------------------------


def trip_start(points_desc: list[dict[str, Any]], home: tuple[float, float], km: float) -> tuple[datetime | None, bool]:
    """When did the trip in progress begin?

    ``points_desc`` are normalized points, newest first. Returns the time of the first point
    after the last one within ``km`` of home, and whether such a home point was found (if
    not, the trip began before the oldest point given).
    """
    later: dict[str, Any] | None = None
    for p in points_desc:
        if p.get("latitude") is None or p.get("longitude") is None:
            continue
        if distance_m(home[0], home[1], p["latitude"], p["longitude"]) / 1000 <= km:
            return (later["timestamp"] if later else p["timestamp"]), True
        later = p
    return (later["timestamp"] if later else None), False


def trip_summary(
    points: list[dict[str, Any]],
    home: tuple[float, float],
    start: datetime | None,
    now: datetime,
    language: str = "en",
) -> dict[str, Any]:
    """Describe the trip in progress from its normalized points (any order).

    The destination is the place farthest from home; countries and cities are listed in
    the order they were reached.
    """
    pts = sorted((p for p in points if p.get("latitude") is not None and p.get("longitude") is not None),
                 key=lambda p: p["timestamp"])
    farthest: dict[str, Any] | None = None
    far_km = 0.0
    countries: list[str] = []
    cities: list[str] = []
    for p in pts:
        km = distance_m(home[0], home[1], p["latitude"], p["longitude"]) / 1000
        if km >= far_km:
            far_km, farthest = km, p
        code = p.get("country_code")
        if code and code not in countries:
            countries.append(code)
        if p.get("city") and p["city"] not in cities:
            cities.append(p["city"])
    last = pts[-1] if pts else None
    begin = start or (pts[0]["timestamp"] if pts else None)
    dest = farthest or last or {}
    code = dest.get("country_code")
    return {
        "start": begin,
        "days": (now.date() - begin.date()).days + 1 if begin else None,
        "destination": dest.get("city") or country_name(code, language, dest.get("country")) if dest else None,
        "country": country_name(code, language, dest.get("country")) if dest else None,
        "country_code": code,
        "flag": flag(code),
        "km_from_home": round(distance_m(home[0], home[1], last["latitude"], last["longitude"]) / 1000, 1) if last else None,
        "farthest_km": round(far_km, 1),
        "countries": [{"code": c, "country": country_name(c, language, c), "flag": flag(c)} for c in countries],
        "cities": cities[:30],
    }


def trip_to_json(trip: dict[str, Any]) -> dict[str, Any]:
    """JSON-safe copy of a trip (datetimes as ISO strings)."""
    return {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in trip.items()}


def trip_from_json(raw: dict[str, Any]) -> dict[str, Any]:
    """Inverse of :func:`trip_to_json`."""
    out = dict(raw)
    for key in ("start", "end"):
        if isinstance(out.get(key), str):
            out[key] = parse_time(out[key])
    return out


# --- CO2 estimate -------------------------------------------------------------------------

# Average speed (km/h) to turn Dawarich's time per travel mode into distance, and grams of
# CO2-equivalent per passenger-km (rounded values of the German Federal Environment Agency,
# UBA, 2023). An estimate – Dawarich reports time per mode, not distance.
MODE_SPEED_KMH: dict[str, float] = {
    "walking": 4.5, "running": 9, "cycling": 15, "driving": 45, "car": 45, "motorcycle": 45,
    "bus": 20, "train": 60, "subway": 30, "tram": 18, "boat": 20, "flying": 600,
}
MODE_CO2_G_PER_KM: dict[str, float] = {
    "walking": 0, "running": 0, "cycling": 0, "driving": 166, "car": 166, "motorcycle": 103,
    "bus": 80, "train": 46, "subway": 55, "tram": 55, "boat": 120, "flying": 214,
}


def co2_estimate(
    travel_modes: dict[str, Any] | None, flights: list[dict[str, Any]] | None = None
) -> dict[str, Any] | None:
    """CO2 estimate from seconds per travel mode (Dawarich digest activityBreakdown).

    Flights (normalized, from AirTrail) replace the time-based guess for flying with their
    real distance; ``by_mode.flying.flights`` is their number.
    """
    by_mode: dict[str, dict[str, float]] = {}
    total = 0.0
    for mode, seconds in (travel_modes or {}).items():
        secs = as_float(seconds.get("duration") if isinstance(seconds, dict) else seconds) or 0
        if mode not in MODE_SPEED_KMH or secs <= 0 or (flights and mode == "flying"):
            continue
        km = secs / 3600 * MODE_SPEED_KMH[mode]
        kg = km * MODE_CO2_G_PER_KM[mode] / 1000
        by_mode[mode] = {"km": round(km), "kg": round(kg, 1)}
        total += kg
    flown = [f["km"] for f in flights or [] if f.get("km")]
    if flown:
        km = sum(flown)
        kg = km * MODE_CO2_G_PER_KM["flying"] / 1000
        by_mode["flying"] = {"km": round(km), "kg": round(kg, 1), "flights": len(flown)}
        total += kg
    if not by_mode:
        return None
    return {"total_kg": round(total, 1), "by_mode": by_mode}


# --- zones and statistics -----------------------------------------------------------------


def zone_for(lat: float | None, lon: float | None, zones: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Smallest zone (``latitude``, ``longitude``, ``radius``) that contains the position."""
    if lat is None or lon is None:
        return None
    hits = [z for z in zones if distance_m(lat, lon, z["latitude"], z["longitude"]) <= z["radius"]]
    return min(hits, key=lambda z: z["radius"]) if hits else None


def distance_statistics(days: dict[str, float], tz: Any) -> list[dict[str, Any]]:
    """Rows for Home Assistant long-term statistics: one per day, cumulative ``sum`` in km.

    ``days`` maps YYYY-MM-DD to km. The row starts at local midnight of that day, rounded
    down to the full UTC hour (statistics must start on the hour).
    """
    rows = []
    total = 0.0
    for day in sorted(days):
        try:
            d = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=tz).astimezone(timezone.utc).replace(minute=0)
        except ValueError:
            continue
        km = float(days[day] or 0)
        total += km
        rows.append({"start": d, "state": round(km, 3), "sum": round(total, 3)})
    return rows


# Attributes trackers use for the moment the position was measured (some report it late)
FIX_TIME_ATTRS = ("last_seen", "last_timestamp", "timestamp", "fix_time", "location_time")
MAX_FIX_AGE = timedelta(days=7)
MAX_FIX_AHEAD = timedelta(minutes=5)


def forward_point(attrs: dict[str, Any], fallback: datetime, now: datetime) -> dict[str, Any] | None:
    """What to send to Dawarich for one tracker state, or None without coordinates.

    The measurement time comes from the tracker when it reports one (ISO or Unix time) and is
    plausible; otherwise the moment Home Assistant received the state. Battery, speed and
    accuracy are read from the attribute names common trackers use.
    """
    lat, lon = as_float(attrs.get("latitude")), as_float(attrs.get("longitude"))
    if lat is None or lon is None:
        return None
    when = fallback
    for key in FIX_TIME_ATTRS:
        fix = parse_time(attrs.get(key))
        if fix is not None and now - MAX_FIX_AGE <= fix <= now + MAX_FIX_AHEAD:
            when = min(fix, now)
            break

    def first(*keys: str) -> float | None:
        for key in keys:
            value = as_float(attrs.get(key))
            if value is not None:
                return value
        return None

    # Overland wants m/s. "speed" is m/s (Companion app, GPSLogger); "velocity" is km/h
    # (OwnTracks reports vel in km/h and Home Assistant copies it unchanged).
    speed = first("speed")
    if speed is None and (kmh := first("velocity")) is not None:
        speed = round(kmh / 3.6, 2)
    battery = first("battery_level", "battery")
    return {
        "latitude": lat,
        "longitude": lon,
        "when": when,
        "accuracy": first("gps_accuracy", "horizontal_accuracy", "accuracy"),
        "vertical_accuracy": first("vertical_accuracy"),
        "altitude": first("altitude"),
        "speed": speed,
        "battery": None if battery is None else int(round(battery)),
    }
