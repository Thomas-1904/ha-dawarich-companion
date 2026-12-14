"""Sensors for Dawarich Companion."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfLength, UnitOfMass, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import DawarichConfigEntry, DawarichCoordinator, DawarichData
from .entity import DawarichEntity
from .countries import country_name, flag
from .parsing import all_time_records, years_summary, as_float, as_int, month_distance, residency_top, visit_to_json, year_stats

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class DawarichSensorDescription(SensorEntityDescription):
    """Sensor description with value and attribute callbacks."""

    value_fn: Callable[[DawarichData, datetime], Any]
    attrs_fn: Callable[[DawarichData, datetime], dict[str, Any] | None] | None = None
    available_fn: Callable[[DawarichData], bool] = lambda data: True


def _stat(key: str) -> Callable[[DawarichData, datetime], Any]:
    return lambda d, now: as_float((d.stats or {}).get(key))


def _year(key: str) -> Callable[[DawarichData, datetime], Any]:
    return lambda d, now: as_float((year_stats(d.stats, now.year) or {}).get(key))


def _today_visits(d: DawarichData, now: datetime) -> list[dict[str, Any]]:
    start = dt_util.start_of_local_day(now)
    return [v for v in d.visits if (v["end"] or now) >= start and v["status"] != "declined"]


def _last_visit(d: DawarichData) -> dict[str, Any] | None:
    visits = [v for v in d.visits if v["status"] != "declined"]
    return visits[-1] if visits else None


def _last_visit_attrs(d: DawarichData, now: datetime) -> dict[str, Any] | None:
    v = _last_visit(d)
    return visit_to_json(v) if v else None


def _visits_today_attrs(d: DawarichData, now: datetime) -> dict[str, Any]:
    return {"visits": [visit_to_json(v) for v in _today_visits(d, now)]}


def _point_attrs(d: DawarichData, now: datetime) -> dict[str, Any] | None:
    p = d.last_point
    if not p:
        return None
    out = {k: v for k, v in p.items() if k != "timestamp"}
    out["age_minutes"] = round((now - p["timestamp"]).total_seconds() / 60)
    return out


def _distance_year_attrs(d: DawarichData, now: datetime) -> dict[str, Any] | None:
    item = year_stats(d.stats, now.year) or {}
    attrs: dict[str, Any] = {"monthly_km": item.get("monthlyDistanceKm")}
    dg = d.digest or {}
    if dg:
        distance = dg.get("distance") or {}
        attrs.update(
            {
                "comparison": distance.get("comparisonText"),
                "year_over_year": dg.get("yearOverYear"),
                "first_time_visits": dg.get("firstTimeVisits"),
                "time_spent_by_location": dg.get("timeSpentByLocation"),
                "travel_patterns": dg.get("travelPatterns"),
            }
        )
    return attrs


def _tracks_today(d: DawarichData, now: datetime) -> list[dict[str, Any]]:
    start = dt_util.start_of_local_day(now)
    return [t for t in d.tracks if t["start"] >= start]


def _distance_today(d: DawarichData, now: datetime) -> float:
    return round(sum(t["km"] or 0 for t in _tracks_today(d, now)), 2)


def _last_trip_attrs(d: DawarichData, now: datetime) -> dict[str, Any] | None:
    if not d.tracks:
        return None
    t = d.tracks[-1]
    return {
        "start": t["start"].isoformat(),
        "end": t["end"].isoformat() if t["end"] else None,
        "duration_min": t["duration_min"],
        "avg_speed": t["avg_speed"],
        "mode": t["mode"],
        "emoji": t["emoji"],
        "trips_today": len(_tracks_today(d, now)),
        **({"flight": t["flight"]} if t.get("flight") else {}),
    }


def _place_attrs(d: DawarichData, now: datetime) -> dict[str, Any] | None:
    p = d.place
    if not p:
        return None
    return {
        "full_name": p["full_name"],
        "source": p["source"],
        "since": p["since"].isoformat() if p["since"] else None,
        "place_id": p["place_id"],
        "distance_m": p["distance_m"],
    }


def _insight(path: tuple[str, ...]) -> Callable[[DawarichData, datetime], Any]:
    def fn(d: DawarichData, now: datetime) -> Any:
        node: Any = d.insights or {}
        for key in path:
            node = node.get(key) if isinstance(node, dict) else None
        return as_float(node) if not isinstance(node, str) else node

    return fn


def _residency_attrs(d: DawarichData, now: datetime) -> dict[str, Any]:
    _, countries = residency_top(d.residency, d.language)
    return {
        "countries": countries,
        "total_tracked_days": as_int((d.residency or {}).get("total_tracked_days")),
    }


def _countries_list(d: DawarichData, now: datetime) -> dict[str, Any] | None:
    totals = (d.insights or {}).get("totals") or {}
    lst = totals.get("countriesList")
    return {"countries": lst} if lst else None


SENSORS: tuple[DawarichSensorDescription, ...] = (
    # --- account totals -------------------------------------------------
    DawarichSensorDescription(
        key="total_distance",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=0,
        value_fn=_stat("totalDistanceKm"),
        attrs_fn=lambda d, now: {"years": years_summary(d.stats), "records": all_time_records(d.stats)} if d.stats else None,
    ),
    DawarichSensorDescription(
        key="total_points",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda d, now: as_int((d.stats or {}).get("totalPointsTracked")),
    ),
    DawarichSensorDescription(
        key="geocoded_points",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d, now: as_int((d.stats or {}).get("totalReverseGeocodedPoints")),
    ),
    DawarichSensorDescription(
        key="countries_total",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d, now: as_int((d.stats or {}).get("totalCountriesVisited")),
    ),
    DawarichSensorDescription(
        key="cities_total",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d, now: as_int((d.stats or {}).get("totalCitiesVisited")),
    ),
    # --- this year / month ---------------------------------------------
    DawarichSensorDescription(
        key="distance_year",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=0,
        value_fn=_year("totalDistanceKm"),
        attrs_fn=_distance_year_attrs,
    ),
    DawarichSensorDescription(
        key="distance_month",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=0,
        value_fn=lambda d, now: month_distance(d.stats, now.year, now.month),
    ),
    DawarichSensorDescription(
        key="countries_year",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d, now: as_int((year_stats(d.stats, now.year) or {}).get("totalCountriesVisited")),
        attrs_fn=_countries_list,
    ),
    DawarichSensorDescription(
        key="cities_year",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d, now: as_int((year_stats(d.stats, now.year) or {}).get("totalCitiesVisited")),
    ),
    # --- live -----------------------------------------------------------
    DawarichSensorDescription(
        key="last_point",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda d, now: d.last_point["timestamp"] if d.last_point else None,
        attrs_fn=_point_attrs,
    ),
    DawarichSensorDescription(
        key="last_visit",
        value_fn=lambda d, now: (_last_visit(d) or {}).get("short_name"),
        attrs_fn=_last_visit_attrs,
        available_fn=lambda d: "visits" not in d.unsupported,
    ),
    DawarichSensorDescription(
        key="visits_today",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d, now: len(_today_visits(d, now)),
        attrs_fn=_visits_today_attrs,
        available_fn=lambda d: "visits" not in d.unsupported,
    ),
    DawarichSensorDescription(
        key="suggested_visits",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d, now: sum(1 for v in d.visits if v["status"] == "suggested"),
        available_fn=lambda d: "visits" not in d.unsupported,
    ),
    # --- insights / residency / places (hourly) -------------------------
    DawarichSensorDescription(
        key="days_traveling_year",
        native_unit_of_measurement=UnitOfTime.DAYS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_insight(("totals", "daysTraveling")),
        available_fn=lambda d: d.insights is not None,
    ),
    DawarichSensorDescription(
        key="current_streak",
        native_unit_of_measurement=UnitOfTime.DAYS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_insight(("activityHeatmap", "currentStreak")),
        available_fn=lambda d: d.insights is not None,
    ),
    DawarichSensorDescription(
        key="longest_streak",
        native_unit_of_measurement=UnitOfTime.DAYS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_insight(("activityHeatmap", "longestStreak")),
        available_fn=lambda d: d.insights is not None,
    ),
    DawarichSensorDescription(
        key="top_country_year",
        value_fn=lambda d, now: residency_top(d.residency, d.language)[0],
        attrs_fn=_residency_attrs,
        available_fn=lambda d: d.residency is not None,
    ),
    DawarichSensorDescription(
        key="places",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d, now: len(d.places) if d.places is not None else None,
        available_fn=lambda d: d.places is not None,
    ),
    DawarichSensorDescription(
        key="current_country",
        value_fn=lambda d, now: country_name(
            (d.last_point or {}).get("country_code"), d.language, (d.last_point or {}).get("country")
        ),
        attrs_fn=lambda d, now: {
            "city": d.last_point.get("city"),
            "country_code": d.last_point.get("country_code"),
            "flag": flag(d.last_point.get("country_code")),
        }
        if d.last_point
        else None,
    ),
    # --- today / where am I ------------------------------------------------
    DawarichSensorDescription(
        key="current_place",
        value_fn=lambda d, now: (d.place or {}).get("name"),
        attrs_fn=_place_attrs,
    ),
    DawarichSensorDescription(
        key="distance_today",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=1,
        value_fn=_distance_today,
        available_fn=lambda d: "tracks" not in d.unsupported,
    ),
    DawarichSensorDescription(
        key="last_trip",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        suggested_display_precision=1,
        value_fn=lambda d, now: d.tracks[-1]["km"] if d.tracks else None,
        attrs_fn=_last_trip_attrs,
        available_fn=lambda d: "tracks" not in d.unsupported,
    ),
    # --- tracking quality (every 30 minutes) --------------------------------
    DawarichSensorDescription(
        key="tracking_quality",
        device_class=SensorDeviceClass.ENUM,
        options=["good", "patchy", "stationary", "off"],
        value_fn=lambda d, now: (d.quality or {}).get("quality"),
        available_fn=lambda d: d.quality is not None,
    ),
    DawarichSensorDescription(
        key="points_24h",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d, now: (d.quality or {}).get("points"),
        available_fn=lambda d: d.quality is not None,
    ),
    DawarichSensorDescription(
        key="largest_gap_24h",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_unit_of_measurement=UnitOfTime.HOURS,
        suggested_display_precision=1,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d, now: (d.quality or {}).get("largest_gap_min"),
        available_fn=lambda d: d.quality is not None,
    ),
    DawarichSensorDescription(
        key="upload_delay",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_display_precision=0,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d, now: (d.upload_delay or {}).get("minutes"),
        attrs_fn=lambda d, now: {
            "point_time": d.upload_delay["point"].isoformat(),
            "measured_at": d.upload_delay["measured"].isoformat(),
        } if d.upload_delay else None,
    ),
    DawarichSensorDescription(
        key="co2_this_year",
        device_class=SensorDeviceClass.WEIGHT,
        native_unit_of_measurement=UnitOfMass.KILOGRAMS,
        suggested_display_precision=0,
        value_fn=lambda d, now: (d.co2 or {}).get("total_kg"),
        attrs_fn=lambda d, now: {"by_mode": d.co2["by_mode"], "estimate": True} if d.co2 else None,
        available_fn=lambda d: "digest" not in d.unsupported,
    ),
    DawarichSensorDescription(
        key="on_this_day",
        value_fn=lambda d, now: (d.on_this_day or [{}])[0].get("place") if d.on_this_day else None,
        attrs_fn=lambda d, now: {"years": d.on_this_day} if d.on_this_day is not None else None,
        available_fn=lambda d: "visits" not in d.unsupported,
    ),
    DawarichSensorDescription(
        key="server_version",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d, now: d.server_version,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: DawarichConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Set up sensors."""
    coordinator = entry.runtime_data
    async_add_entities(DawarichSensor(coordinator, d) for d in SENSORS)
    if coordinator.forwarder is not None:
        async_add_entities([ForwardingSensor(coordinator)])


class DawarichSensor(DawarichEntity, SensorEntity):
    """A Dawarich sensor."""

    entity_description: DawarichSensorDescription
    _unrecorded_attributes = frozenset(
        {
            "years", "records", "monthly_km", "first_time_visits", "time_spent_by_location", "travel_patterns",
            "year_over_year", "comparison", "visits", "countries",
        }
    )

    def __init__(self, coordinator: DawarichCoordinator, description: DawarichSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def available(self) -> bool:
        return super().available and self.entity_description.available_fn(self.coordinator.data)

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self.coordinator.data, dt_util.now())

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.attrs_fn is None:
            return None
        return self.entity_description.attrs_fn(self.coordinator.data, dt_util.now())


class ForwardingSensor(DawarichEntity, SensorEntity):
    """Status of sending Home Assistant trackers to Dawarich (only when forwarding is set up)."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["ok", "error", "unavailable", "no_location", "waiting"]
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _unrecorded_attributes = frozenset({"trackers"})

    def __init__(self, coordinator: DawarichCoordinator) -> None:
        super().__init__(coordinator, "forwarding")
        self._forwarder = coordinator.forwarder

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._forwarder.async_add_listener(self.async_write_ha_state))

    @property
    def native_value(self) -> str:
        return self._forwarder.overall

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "trackers": {
                entity_id: {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in status.items()}
                for entity_id, status in self._forwarder.status.items()
            },
            "sent": self._forwarder.sent,
            "failed": self._forwarder.failed,
        }
