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
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    DawarichAuthError,
    DawarichClient,
    DawarichConnectionError,
    DawarichError,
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
    as_float,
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
    normalize_visits,
    point_times,
    residency_top,
    stationary_check,
    tracking_quality,
)

_LOGGER = logging.getLogger(__name__)

SLOW_INTERVAL = timedelta(hours=1)
QUALITY_INTERVAL = timedelta(minutes=30)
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
        self._unsupported: set[str] = set()
        self._quality_at: datetime | None = None
        self._times: list[datetime] = []
        self._prev: DawarichData | None = None
        self._otd: list[dict[str, Any]] | None = None
        self._otd_day: Any = None
        self._years: dict[int, tuple[datetime, dict[str, Any]]] = {}

    async def _optional(self, key: str, coro: Any) -> Any:
        """Run an optional endpoint; remember 404s so we stop asking."""
        if key in self._unsupported:
            coro.close()
            return None
        try:
            return await coro
        except DawarichNotSupported:
            _LOGGER.info("Dawarich endpoint for %s not available on this server, skipping", key)
            self._unsupported.add(key)
        except DawarichAuthError:
            if key in ("family", "photos"):  # feature not enabled for this account (experimental)
                self._unsupported.add(key)
                return None
            raise
        except DawarichError as err:
            _LOGGER.debug("Optional endpoint %s failed: %s", key, err)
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
            if self._quality_at is None or now - self._quality_at >= QUALITY_INTERVAL:
                times_raw = await self._optional("quality", self.client.points_window(now - timedelta(hours=24), now))
                if times_raw is not None:
                    self._times = point_times(times_raw)
                    self._quality_at = now

            if self._slow_at is None or now - self._slow_at >= SLOW_INTERVAL:
                year = local_now.year
                self._slow = {
                    "residency": await self._optional("residency", self.client.residency(year)),
                    "insights": await self._optional("insights", self.client.insights(year)),
                    "digest": await self._optional("digest", self.client.digest(year)),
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
        stale_hours = opts.get(CONF_STALE_HOURS, DEFAULT_STALE_HOURS)
        stationary = stationary_check(
            last_point,
            now,
            stale_hours,
            max(float(opts.get(CONF_PLACE_RADIUS, DEFAULT_PLACE_RADIUS)), STATIONARY_MIN_RADIUS),
            self._presence(),
            visits,
        )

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
            tracks=normalize_tracks(tracks_raw) if tracks_raw is not None else [],
            quality=(
                tracking_quality(
                    times,
                    now,
                    stale_hours,
                    [(v["start"], v["end"] or now) for v in visits if v["status"] != "declined"],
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
        data.events = self._detect_events(self._prev, data)
        self._prev = data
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
        }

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
        stats = self.data.stats if self.data else None
        until = local_now.date().isoformat() if year == local_now.year else None
        review = year_review(year, stats, digest, residency, insights, self.hass.config.language or "en", until)
        review["years"] = years_summary(stats)
        review["records_all_time"] = all_time_records(stats)
        review["on_this_day"] = self.data.on_this_day if self.data else None
        self._years[year] = (now, review)
        return review

    async def async_force_slow_refresh(self) -> None:
        """Refresh including the hourly data."""
        self._slow_at = None
        await self.async_request_refresh()
