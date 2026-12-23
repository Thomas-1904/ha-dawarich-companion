"""Data update coordinator for Companion for Dawarich."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    DawarichAuthError,
    DawarichClient,
    DawarichConnectionError,
    DawarichError,
    DawarichForbidden,
    DawarichNotSupported,
    DawarichRateLimited,
)
from .const import (
    CONF_REPAIR_ON_STALE,
    CONF_SCAN_INTERVAL,
    CONF_STALE_HOURS,
    CONF_PLACE_RADIUS,
    CONF_PRESENCE_ENTITY,
    CONF_VISIT_DAYS,
    CONF_AUTO_CONFIRM_ZONES,
    CONF_IMPORT_STATISTICS,
    CONF_TRIP_DISTANCE,
    DEFAULT_AUTO_CONFIRM_ZONES,
    DEFAULT_IMPORT_STATISTICS,
    DEFAULT_TRIP_DISTANCE,
    DEFAULT_PLACE_RADIUS,
    STATIONARY_MIN_RADIUS,
    DEFAULT_REPAIR_ON_STALE,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_STALE_HOURS,
    DEFAULT_VISIT_DAYS,
    DOMAIN,
    EVENT_COMPANION,
)
from .countries import country_name, flag
from .parsing import (
    parse_time,
    as_float,
    co2_estimate,
    daily_distance,
    distance_m,
    distance_statistics,
    trip_from_json,
    trip_start,
    trip_summary,
    trip_to_json,
    zone_for,
    all_time_records,
    current_place,
    on_this_day,
    year_review,
    years_summary,
    normalize_family,
    normalize_photos,
    normalize_places,
    normalize_point,
    normalize_tracks,
    normalize_flights,
    merge_flights,
    merge_trip,
    normalize_visits,
    point_times,
    residency_top,
    stationary_check,
    tracking_quality,
)

_LOGGER = logging.getLogger(__name__)

SLOW_INTERVAL = timedelta(hours=1)
QUALITY_INTERVAL = timedelta(minutes=30)
TRIP_INTERVAL = timedelta(hours=1)
TRIP_SEARCH_DAYS = 120
TRIP_SEARCH_PAGES = 5
TRIP_PAGE_SIZE = 2000
MAX_TRIPS_STORED = 300
MIN_TRIP = timedelta(hours=3)
PRESENCE_GRACE = timedelta(hours=1)
# Tracking apps go to sleep on arrival and upload the last minutes with the next move, so the newest
# point is often still on the way home. Staying put since at most this long after it is no outage.
SETTLE_LIMIT = timedelta(hours=1)
SETTLE_EARLY = timedelta(minutes=15)
SETTLE_ZONE_RADIUS = 500  # metres
RETRY_UNSUPPORTED = timedelta(hours=24)
STATS_RETRY = timedelta(hours=1)
TRIP_REFRESH_SIZE = 10000
STORE_VERSION = 1
MIN_SERVER_VERSION = (1, 0)


@dataclass
class DawarichData:
    """Snapshot of everything the entities need."""

    stats: dict[str, Any] | None = None
    last_point: dict[str, Any] | None = None
    visits: list[dict[str, Any]] = field(default_factory=list)
    family: list[dict[str, Any]] | None = None
    residency: dict[str, Any] | None = None
    insights: dict[str, Any] | None = None
    digest: dict[str, Any] | None = None
    places: list[dict[str, Any]] | None = None
    photos: list[dict[str, Any]] | None = None
    tracks: list[dict[str, Any]] = field(default_factory=list)
    quality: dict[str, Any] | None = None
    stationary: dict[str, Any] | None = None
    upload_delay: dict[str, Any] | None = None
    trip: dict[str, Any] | None = None
    trips: list[dict[str, Any]] = field(default_factory=list)
    co2: dict[str, Any] | None = None
    place: dict[str, Any] | None = None
    events: list[tuple[str, str, dict[str, Any]]] = field(default_factory=list)
    language: str = "en"
    on_this_day: list[dict[str, Any]] | None = None
    server_version: str | None = None
    unsupported: set[str] = field(default_factory=set)
    updated: datetime | None = None


type DawarichConfigEntry = ConfigEntry[DawarichCoordinator]


class DawarichCoordinator(DataUpdateCoordinator[DawarichData]):
    """Poll Dawarich. Fast data every scan interval, slow data once an hour."""

    config_entry: DawarichConfigEntry

    def __init__(self, hass: HomeAssistant, entry: DawarichConfigEntry, client: DawarichClient) -> None:
        minutes = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(minutes=minutes),
        )
        self.client = client
        self.forwarder: Any = None
        self._slow_at: datetime | None = None
        self._slow: dict[str, Any] = {}
        self._unsupported: dict[str, datetime] = {}
        self._quality_at: datetime | None = None
        self._times: list[datetime] = []
        self._prev: DawarichData | None = None
        self._otd: list[dict[str, Any]] | None = None
        self._otd_day: Any = None
        self._years: dict[int, tuple[datetime, dict[str, Any]]] = {}
        self._newest_seen: datetime | None = None
        self._upload_delay: dict[str, Any] | None = None
        self._trip: dict[str, Any] | None = None
        self._trip_at: datetime | None = None
        self._trips: list[dict[str, Any]] = []
        self._pending_events: list[tuple[str, str, dict[str, Any]]] = []
        self._confirm_tried: set[Any] = set()
        self._stats_day: Any = None
        self._stats_retry_at: datetime | None = None
        self._skip_delay_once = False
        self._presence_bad_since: datetime | None = None
        # where the presence entity has been staying: {"entity_id", "latitude", "longitude", "zone", "since", "seen"}
        self._settled: dict[str, Any] | None = None
        self._stays: list[tuple[datetime, datetime]] = []  # finished stays of the last 24 hours
        self._store: Store[dict[str, Any]] = Store(hass, STORE_VERSION, f"{DOMAIN}.{entry.entry_id}")

    async def async_load_store(self) -> None:
        """Load finished trips saved by an earlier run."""
        stored = await self._store.async_load() or {}
        self._trips = [trip_from_json(t) for t in stored.get("trips", []) if isinstance(t, dict)]
        self._newest_seen = parse_time(stored.get("newest_seen"))
        delay = stored.get("upload_delay")
        if isinstance(delay, dict) and parse_time(delay.get("point")) and parse_time(delay.get("measured")):
            self._upload_delay = {"minutes": delay.get("minutes"), "point": parse_time(delay["point"]), "measured": parse_time(delay["measured"])}
        settled = stored.get("settled")
        if isinstance(settled, dict) and parse_time(settled.get("since")) and parse_time(settled.get("seen")):
            self._settled = {**settled, "since": parse_time(settled["since"]), "seen": parse_time(settled["seen"])}
        for stay in stored.get("stays") or []:
            start, end = (parse_time(stay[0]), parse_time(stay[1])) if len(stay) == 2 else (None, None)
            if start and end:
                self._stays.append((start, end))
        # a point that arrived while Home Assistant was down would count the downtime as delay
        self._skip_delay_once = True

    def _store_data(self) -> dict[str, Any]:
        return {
            "trips": [trip_to_json(t) for t in self._trips],
            "newest_seen": self._newest_seen.isoformat() if self._newest_seen else None,
            "upload_delay": trip_to_json(self._upload_delay) if self._upload_delay else None,
            "settled": trip_to_json(self._settled) if self._settled else None,
            "stays": [[start.isoformat(), end.isoformat()] for start, end in self._stays],
        }

    async def async_save_store(self) -> None:
        """Write trips, newest point and upload delay now (on unload)."""
        await self._store.async_save(self._store_data())

    async def _async_save_trips(self) -> None:
        self._trips = self._trips[-MAX_TRIPS_STORED:]
        await self._store.async_save(self._store_data())

    async def _optional(self, key: str, coro: Any) -> Any:
        """Run an optional endpoint; after a 404 or 403 ask again only once a day."""
        now = dt_util.utcnow()
        since = self._unsupported.get(key)
        if since is not None and now - since < RETRY_UNSUPPORTED:
            coro.close()
            return None
        try:
            result = await coro
        except (DawarichNotSupported, DawarichForbidden) as err:
            if key == "digest" and isinstance(err, DawarichNotSupported):
                return None  # no digest for this year yet (every January) – the endpoint itself exists
            if since is None:
                _LOGGER.info("Dawarich endpoint for %s not available for this server or account, skipping", key)
            self._unsupported[key] = now
        except DawarichAuthError:
            if key == "photos":  # Dawarich answers 401 when no photo service is connected
                self._unsupported[key] = now
                return None
            raise
        except DawarichRateLimited:
            raise
        except DawarichError as err:
            _LOGGER.debug("Optional endpoint %s failed: %s", key, err)
        else:
            self._unsupported.pop(key, None)
            return result
        return None

    async def _async_update_data(self) -> DawarichData:
        now = dt_util.utcnow()
        local_now = dt_util.now()
        days = self.config_entry.options.get(CONF_VISIT_DAYS, DEFAULT_VISIT_DAYS)
        try:
            stats = await self.client.stats()
            point_raw = await self._optional("points", self.client.latest_point(now - timedelta(days=30), now))
            visits_raw = await self._optional(
                "visits",
                self.client.visits(dt_util.start_of_local_day() - timedelta(days=days - 1), now + timedelta(hours=1)),
            )
            family_raw = await self._optional("family", self.client.family_locations())
            tracks_raw = await self._optional(
                "tracks", self.client.tracks(dt_util.start_of_local_day() - timedelta(days=1), now)
            )
            flights_raw = await self._optional(
                "flights", self.client.flights(dt_util.start_of_local_day() - timedelta(days=1), now)
            )
            if self._quality_at is None or now - self._quality_at >= QUALITY_INTERVAL:
                times_raw = await self._optional("quality", self.client.all_points(now - timedelta(hours=24), now))
                if times_raw is not None:
                    self._times = point_times(times_raw)
                    self._quality_at = now

            if self._slow_at is None or now - self._slow_at >= SLOW_INTERVAL:
                year = local_now.year
                self._slow = {
                    "residency": await self._optional("residency", self.client.residency(year)),
                    "insights": await self._optional("insights", self.client.insights(year)),
                    "digest": await self._optional("digest", self.client.digest(year)),
                    "flights": await self._optional(
                        "flights", self.client.flights(dt_util.start_of_local_day(local_now.replace(month=1, day=1)), now)
                    ),
                    "places": await self._optional("places", self.client.places("all")),
                    "photos": await self._optional(
                        "photos", self.client.photos(dt_util.start_of_local_day() - timedelta(days=6), now)
                    ),
                }
                self._slow_at = now
            if self.data is not None and self._otd_day != local_now.date() and "visits" not in self._unsupported:
                self._otd = await self._load_on_this_day(stats, local_now)
                self._otd_day = local_now.date()
        except DawarichAuthError as err:
            raise ConfigEntryAuthFailed("Dawarich API key rejected") from err
        except DawarichRateLimited as err:
            raise UpdateFailed(str(err), retry_after=err.retry_after) from err
        except DawarichConnectionError as err:
            raise UpdateFailed(f"Dawarich not reachable: {err}") from err
        except DawarichError as err:
            raise UpdateFailed(str(err)) from err

        places = self._slow.get("places")
        if isinstance(places, dict):
            places = places.get("places") or places.get("data")
        photos = self._slow.get("photos")
        last_point = normalize_point(point_raw)
        visits = normalize_visits(visits_raw) if visits_raw is not None else []
        opts = self.config_entry.options
        times = list(self._times)
        if last_point and (not times or last_point["timestamp"] > times[-1]):
            times.append(last_point["timestamp"])
        store_delay = 1800  # only so that a restart knows how long the presence entity has been staying
        if last_point:
            newest = last_point["timestamp"]
            if self._newest_seen is not None and newest > self._newest_seen and not self._skip_delay_once:
                # The newest point first showed up now: how long did it take to reach Dawarich?
                self._upload_delay = {
                    "minutes": max(0, round((now - newest).total_seconds() / 60)),
                    "point": newest,
                    "measured": now,
                }
            if self._newest_seen is None or newest > self._newest_seen:
                self._newest_seen = newest
                store_delay = 120
        self._skip_delay_once = False
        try:
            await self._update_trip(last_point, now)
        except DawarichRateLimited as err:
            _LOGGER.debug("Trip detection postponed: %s", err)
        except DawarichError as err:
            _LOGGER.debug("Trip detection failed: %s", err)
        if opts.get(CONF_AUTO_CONFIRM_ZONES, DEFAULT_AUTO_CONFIRM_ZONES):
            await self._auto_confirm(visits)
        stale_hours = opts.get(CONF_STALE_HOURS, DEFAULT_STALE_HOURS)
        stationary = stationary_check(
            last_point,
            now,
            stale_hours,
            max(float(opts.get(CONF_PLACE_RADIUS, DEFAULT_PLACE_RADIUS)), STATIONARY_MIN_RADIUS),
            self._presence(),
            visits,
        )
        settled = self._track_presence(now, stale_hours)
        if (
            stationary is None
            and settled is not None
            and last_point
            and last_point["latitude"] is not None
            and last_point["longitude"] is not None
            and -SETTLE_EARLY <= settled["since"] - last_point["timestamp"] <= SETTLE_LIMIT
        ):
            away = distance_m(last_point["latitude"], last_point["longitude"], settled["latitude"], settled["longitude"])
            stationary = {"source": "entity", "distance_m": round(away)}
        self._check_presence(now, stale_hours)
        self._store.async_delay_save(self._store_data, store_delay)

        flights = normalize_flights(flights_raw) if flights_raw is not None else []
        data = DawarichData(
            stats=stats if isinstance(stats, dict) else None,
            last_point=last_point,
            visits=visits,
            family=normalize_family(family_raw) if family_raw is not None else None,
            residency=self._slow.get("residency"),
            insights=self._slow.get("insights"),
            digest=self._slow.get("digest"),
            places=places if isinstance(places, list) else None,
            photos=normalize_photos(photos) if photos is not None else None,
            stationary=stationary,
            upload_delay=self._upload_delay,
            trip=dict(self._trip["summary"], start_known=self._trip["start_known"]) if self._trip else None,
            trips=list(self._trips),
            co2=co2_estimate(
                ((self._slow.get("digest") or {}).get("travelPatterns") or {}).get("activityBreakdown"),
                normalize_flights(self._slow.get("flights")),
            ),
            tracks=merge_flights(normalize_tracks(tracks_raw) if tracks_raw is not None else [], flights),
            quality=(
                tracking_quality(
                    times,
                    now,
                    stale_hours,
                    [(v["start"], v["end"] or now) for v in visits if v["status"] != "declined"]
                    # in the air the phone is in flight mode: a flight is no gap
                    + [(f["start"], f["end"]) for f in flights if f["end"] is not None]
                    # the presence entity did not move: nothing to record
                    + self._stays
                    + ([(settled["since"], now)] if settled is not None else [])
                    # standing still at the last point: the silence since then is no gap
                    + ([(last_point["timestamp"], now)] if stationary is not None and last_point else []),
                    stationary is not None,
                )
                if "quality" not in self._unsupported
                else None
            ),
            place=current_place(
                visits,
                last_point,
                normalize_places(places if isinstance(places, list) else []),
                float(opts.get(CONF_PLACE_RADIUS, DEFAULT_PLACE_RADIUS)),
            ),
            language=self.hass.config.language or "en",
            on_this_day=self._otd,
            server_version=self.client.server_version,
            unsupported=set(self._unsupported),
            updated=now,
        )
        self._update_repair(data, now)
        self._check_version(data.server_version)
        data.events = self._detect_events(self._prev, data) + self._pending_events
        self._pending_events = []
        self._prev = data
        if (
            opts.get(CONF_IMPORT_STATISTICS, DEFAULT_IMPORT_STATISTICS)
            and self._stats_day != local_now.date()
            and (self._stats_retry_at is None or now >= self._stats_retry_at)
            and "recorder" in self.hass.config.components
        ):
            self._stats_day = local_now.date()
            self.config_entry.async_create_background_task(
                self.hass, self._async_import_statistics(stats), f"{DOMAIN} statistics import"
            )
        for key, event_type, attrs in data.events:
            self.hass.bus.async_fire(
                EVENT_COMPANION,
                {"config_entry_id": self.config_entry.entry_id, "kind": key, "type": event_type, **attrs},
            )
        return data

    @staticmethod
    def _detect_events(prev: DawarichData | None, data: DawarichData) -> list[tuple[str, str, dict[str, Any]]]:
        """Compare with the previous snapshot. Nothing fires on the first refresh after start."""
        if prev is None:
            return []
        events: list[tuple[str, str, dict[str, Any]]] = []
        old = (prev.place or {}).get("full_name")
        new = (data.place or {}).get("full_name")
        if old != new:
            if old:
                events.append(("place", "left", {"place": prev.place["name"], "full_name": old}))
            if new:
                events.append(("place", "arrived", {"place": data.place["name"], "full_name": new,
                                                    "source": data.place["source"]}))
        p_old, p_new = prev.last_point or {}, data.last_point or {}
        # Compare country codes when known: Dawarich mixes languages ("Germany" / "Deutschland").
        key_old = p_old.get("country_code") or p_old.get("country")
        key_new = p_new.get("country_code") or p_new.get("country")
        same_kind = bool(p_old.get("country_code")) == bool(p_new.get("country_code"))
        if key_new and key_old and same_kind and key_new.lower() != key_old.lower():
            _, seen = residency_top(prev.residency, data.language)
            known = {c["code"] for c in seen if c["code"]} | {c["country"] for c in seen}
            first = (p_new.get("country_code") or p_new.get("country")) not in known
            events.append(("region", "country_changed", {
                "country": country_name(p_new.get("country_code"), data.language, p_new.get("country")),
                "country_code": p_new.get("country_code"),
                "flag": flag(p_new.get("country_code")),
                "previous": country_name(p_old.get("country_code"), data.language, p_old.get("country")),
                "first_this_year": first,
            }))
        if p_new.get("city") and p_old.get("city") and p_new["city"] != p_old["city"]:
            events.append(("region", "city_changed", {"city": p_new["city"], "previous": p_old["city"],
                                                      "country": p_new.get("country")}))
        return events

    def _check_version(self, version: str | None) -> None:
        """Warn once when the server is older than the API this integration expects."""
        issue_id = f"server_too_old_{self.config_entry.entry_id}"
        parts = [int(p) for p in (version or "").lstrip("v").split(".")[:2] if p.isdigit()]
        if len(parts) == 2 and tuple(parts) < MIN_SERVER_VERSION:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="server_too_old",
                translation_placeholders={"version": version or "?", "minimum": ".".join(map(str, MIN_SERVER_VERSION))},
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)

    async def _update_trip(self, last_point: dict[str, Any] | None, now: datetime) -> None:
        """Start, refresh or end the trip in progress (more than trip distance from home)."""
        if not last_point or last_point.get("latitude") is None:
            return
        home = (self.hass.config.latitude, self.hass.config.longitude)
        limit = float(self.config_entry.options.get(CONF_TRIP_DISTANCE, DEFAULT_TRIP_DISTANCE))
        language = self.hass.config.language or "en"
        away = distance_m(home[0], home[1], last_point["latitude"], last_point["longitude"]) / 1000 > limit
        if not away:
            if self._trip is not None:
                ended = dict(self._trip["summary"], end=last_point["timestamp"], start_known=self._trip["start_known"])
                self._trip = None
                begin = ended.get("start")
                if begin is not None and ended["end"] - begin < MIN_TRIP:
                    return  # a stray far-away point, not a trip
                self._trips.append(ended)
                await self._async_save_trips()
                self._pending_events.append(("region", "trip_ended", _trip_event(ended)))
            return
        if self._trip is not None and self._trip_at and now - self._trip_at < TRIP_INTERVAL:
            return
        if self._trip is None:
            # Walk back through the points until the last one near home: that is where the trip began.
            collected: list[dict[str, Any]] = []
            start, found = None, False
            for page in range(1, TRIP_SEARCH_PAGES + 1):
                raw = await self.client.points_window(now - timedelta(days=TRIP_SEARCH_DAYS), now, TRIP_PAGE_SIZE, page)
                batch = [p for p in (normalize_point(r) for r in _items(raw)) if p]
                collected.extend(batch)
                start, found = trip_start(collected, home, limit)
                if found or len(batch) < TRIP_PAGE_SIZE:
                    break
            points = [p for p in collected if start is None or p["timestamp"] >= start]
            self._trip = {"start": start, "start_known": found, "summary": trip_summary(points, home, start, now, language)}
            if self.data is not None:  # not on the first refresh after a restart
                self._pending_events.append(("region", "trip_started", _trip_event(self._trip["summary"])))
        else:
            start = self._trip["start"] or now - timedelta(days=TRIP_SEARCH_DAYS)
            raw = _items(await self.client.points_window(start, now, TRIP_REFRESH_SIZE))
            points = [p for p in (normalize_point(r) for r in raw) if p]
            summary = trip_summary(points, home, self._trip["start"], now, language)
            if len(raw) >= TRIP_REFRESH_SIZE:  # long trip: the first days are no longer in this window
                summary = merge_trip(self._trip["summary"], summary)
            self._trip["summary"] = summary
        self._trip_at = now

    async def _auto_confirm(self, visits: list[dict[str, Any]]) -> None:
        """Confirm suggested visits inside a Home Assistant zone and name them after it."""
        zones = []
        for state in self.hass.states.async_all("zone"):
            lat, lon = as_float(state.attributes.get("latitude")), as_float(state.attributes.get("longitude"))
            if lat is None or lon is None or state.attributes.get("passive"):
                continue
            zones.append({"name": state.name, "latitude": lat, "longitude": lon,
                          "radius": as_float(state.attributes.get("radius")) or 100})
        for v in visits:
            if v["status"] != "suggested" or v.get("id") is None or v["id"] in self._confirm_tried:
                continue
            zone = zone_for(v.get("latitude"), v.get("longitude"), zones)
            if zone is None:
                continue
            self._confirm_tried.add(v["id"])
            try:
                await self.client.update_visit(v["id"], status="confirmed", name=zone["name"])
            except DawarichError as err:
                _LOGGER.debug("Could not confirm visit %s: %s", v["id"], err)
                continue
            v.update(status="confirmed", name=zone["name"], short_name=zone["name"])

    async def _async_import_statistics(self, stats: Any) -> None:
        """Daily distance of every year as Home Assistant long-term statistics (external)."""
        from homeassistant.components.recorder.statistics import async_add_external_statistics  # noqa: PLC0415

        days: dict[str, float] = {}
        today = dt_util.now().date().isoformat()
        for item in years_summary(stats if isinstance(stats, dict) else None):
            if item["km"] <= 0:
                continue
            try:
                raw = await self.client.insights(item["year"])
            except DawarichError as err:
                # The sums are cumulative: without this year every later sum would be too low.
                _LOGGER.debug("Statistics: insights for %s failed, trying again later: %s", item["year"], err)
                self._stats_day = None
                self._stats_retry_at = dt_util.utcnow() + STATS_RETRY
                return
            days.update(daily_distance(raw if isinstance(raw, dict) else None, today)["days"])
        rows = distance_statistics(days, dt_util.get_default_time_zone())
        if not rows:
            return
        object_id = "distance_" + "".join(c if c.isalnum() else "_" for c in self.config_entry.entry_id.lower())
        metadata: dict[str, Any] = {
            "has_sum": True,
            "name": "Dawarich distance",
            "source": DOMAIN,
            "statistic_id": f"{DOMAIN}:{object_id}",
            "unit_of_measurement": "km",
            "unit_class": "distance",
        }
        try:
            from homeassistant.components.recorder.models import StatisticMeanType  # noqa: PLC0415

            metadata["mean_type"] = StatisticMeanType.NONE
        except ImportError:  # older Home Assistant
            metadata["has_mean"] = False
        async_add_external_statistics(self.hass, metadata, rows)  # type: ignore[arg-type]
        _LOGGER.debug("Imported %s days of distance statistics", len(rows))

    def _presence(self) -> dict[str, Any] | None:
        """Current position of the optional presence entity (person or device tracker)."""
        entity_id = self.config_entry.options.get(CONF_PRESENCE_ENTITY)
        state = self.hass.states.get(entity_id) if entity_id else None
        if state is None:
            return None
        attrs = state.attributes
        return {
            "latitude": as_float(attrs.get("latitude")),
            "longitude": as_float(attrs.get("longitude")),
            "accuracy": as_float(attrs.get("gps_accuracy")),
            # last_reported moves on every report, even when a phone lying still sends the same position
            "updated": getattr(state, "last_reported", None) or state.last_updated,
            "zone": None if state.state in ("not_home", "unknown", "unavailable") else state.state,
        }

    def _track_presence(self, now: datetime, stale_hours: float) -> dict[str, Any] | None:
        """Remember since when the presence entity stays where it is; None without a usable position."""
        self._stays = [s for s in self._stays if s[1] > now - timedelta(hours=24)]
        pos = self._presence()
        if (
            pos is None
            or pos["latitude"] is None
            or pos["longitude"] is None
            or now - pos["updated"] > timedelta(hours=stale_hours)
        ):
            return None
        entity_id = self.config_entry.options.get(CONF_PRESENCE_ENTITY)
        cur = self._settled
        if cur is not None and cur.get("entity_id") != entity_id:  # another entity was chosen in the options
            cur, self._stays = None, []
        # not seen for a while (Home Assistant was down): nobody knows whether it moved
        max_gap = max(timedelta(hours=1), 3 * (self.update_interval or timedelta(0)))
        if cur is not None and now - cur["seen"] <= max_gap:
            # inside one zone the position may jump further, but a zone can also be a whole town
            same_zone = pos["zone"] is not None and pos["zone"] == cur.get("zone")
            limit = SETTLE_ZONE_RADIUS if same_zone else STATIONARY_MIN_RADIUS
            moved = distance_m(cur["latitude"], cur["longitude"], pos["latitude"], pos["longitude"])
            if moved <= limit + (pos["accuracy"] or 0):
                cur["seen"] = now
                return cur
        if cur is not None and cur["seen"] > cur["since"]:
            self._stays.append((cur["since"], cur["seen"]))
        self._settled = {
            "entity_id": entity_id, "latitude": pos["latitude"], "longitude": pos["longitude"], "zone": pos["zone"],
            "since": now, "seen": now,
        }
        return self._settled

    def _check_presence(self, now: datetime, stale_hours: float) -> None:
        """Repair notice when the presence entity gives no usable position for an hour.

        Without it the stationary check silently falls back to visits, and a phone lying still at
        home can raise a false "tracking stopped" notice.
        """
        entity_id = self.config_entry.options.get(CONF_PRESENCE_ENTITY)
        issue_id = f"presence_unusable_{self.config_entry.entry_id}"
        presence = self._presence() if entity_id else None
        usable = (
            not entity_id
            or presence is not None
            and presence["latitude"] is not None
            and presence["longitude"] is not None
            and presence["updated"] is not None
            and now - presence["updated"] <= timedelta(hours=stale_hours)
        )
        if usable:
            self._presence_bad_since = None
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return
        if self._presence_bad_since is None:
            self._presence_bad_since = now
        if now - self._presence_bad_since >= PRESENCE_GRACE:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="presence_unusable",
                translation_placeholders={"entity": entity_id},
            )

    def _update_repair(self, data: DawarichData, now: datetime) -> None:
        """Raise or clear the repair issue when tracking stopped."""
        issue_id = f"tracking_stale_{self.config_entry.entry_id}"
        opts = self.config_entry.options
        hours = opts.get(CONF_STALE_HOURS, DEFAULT_STALE_HOURS)
        stale = data.last_point is None or now - data.last_point["timestamp"] > timedelta(hours=hours)
        stale = stale and data.stationary is None
        if stale and opts.get(CONF_REPAIR_ON_STALE, DEFAULT_REPAIR_ON_STALE):
            last = data.last_point["timestamp"] if data.last_point else None
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                is_persistent=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="tracking_stale",
                translation_placeholders={
                    "account": self.config_entry.title,
                    "hours": str(hours),
                    "last": dt_util.as_local(last).strftime("%Y-%m-%d %H:%M") if last else "–",
                },
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)

    async def _load_on_this_day(self, stats: Any, local_now: datetime) -> list[dict[str, Any]]:
        """Visits on today's date in every earlier year with data (once a day)."""
        per_year: dict[int, list[dict[str, Any]]] = {}
        for item in years_summary(stats if isinstance(stats, dict) else None)[:20]:
            year = item["year"]
            if year >= local_now.year or item["km"] <= 0:
                continue
            try:
                day = local_now.replace(year=year, hour=0, minute=0, second=0, microsecond=0)
            except ValueError:  # 29 February
                continue
            try:
                raw = await self.client.visits(day, day + timedelta(days=1))
            except DawarichRateLimited:
                raise
            except DawarichError as err:
                _LOGGER.debug("On-this-day visits for %s failed: %s", year, err)
                continue
            per_year[year] = normalize_visits(raw)
        return on_this_day(per_year)

    async def async_year_review(self, year: int) -> dict[str, Any]:
        """Year review for any year, cached (1 h for this year, 24 h for past years)."""
        now = dt_util.utcnow()
        local_now = dt_util.now()
        ttl = timedelta(hours=1) if year == local_now.year else timedelta(hours=24)
        cached = self._years.get(year)
        if cached and now - cached[0] < ttl:
            return cached[1]
        # Call directly: a 404 for one year (e.g. no digest generated yet) must not
        # switch the endpoint off for the hourly refresh of the current year.
        current = year == local_now.year
        fetched: dict[str, Any] = {}
        for key, call in (("digest", self.client.digest), ("residency", self.client.residency), ("insights", self.client.insights)):
            try:
                fetched[key] = await call(year)
            except DawarichRateLimited:
                raise
            except DawarichError as err:
                _LOGGER.debug("Year review %s: %s for %s failed: %s", year, key, year, err)
                fetched[key] = self._slow.get(key) if current else None
        digest, residency, insights = fetched["digest"], fetched["residency"], fetched["insights"]
        flights_raw = self._slow.get("flights") if current else None
        if not current and "flights" not in self._unsupported:
            start = dt_util.start_of_local_day(local_now.replace(year=year, month=1, day=1))
            try:
                flights_raw = await self.client.flights(start, start.replace(year=year + 1))
            except DawarichRateLimited:
                raise
            except DawarichError as err:
                _LOGGER.debug("Year review %s: flights failed: %s", year, err)
        stats = self.data.stats if self.data else None
        until = local_now.date().isoformat() if year == local_now.year else None
        review = year_review(
            year, stats, digest, residency, insights, self.hass.config.language or "en", until, normalize_flights(flights_raw)
        )
        review["years"] = years_summary(stats)
        review["records_all_time"] = all_time_records(stats)
        review["on_this_day"] = self.data.on_this_day if self.data else None
        self._years[year] = (now, review)
        return review

    async def async_force_slow_refresh(self) -> None:
        """Refresh including the hourly data."""
        self._slow_at = None
        await self.async_request_refresh()


def _items(raw: Any) -> list[dict[str, Any]]:
    """Points from a /points response (list or wrapped)."""
    items = raw if isinstance(raw, list) else (raw or {}).get("points") or (raw or {}).get("data") or []
    return [i for i in items if isinstance(i, dict)]


def _trip_event(trip: dict[str, Any]) -> dict[str, Any]:
    """Event payload for trip_started / trip_ended."""
    return {
        k: (v.isoformat() if isinstance(v, datetime) else v)
        for k, v in trip.items()
        if k in ("destination", "country", "country_code", "flag", "start", "end", "days", "farthest_km", "km_from_home")
    }
