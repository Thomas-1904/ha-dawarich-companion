"""Binary sensors: tracking watchdog and server connectivity."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import CONF_STALE_HOURS, DEFAULT_STALE_HOURS
from .coordinator import DawarichConfigEntry
from .entity import DawarichEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: DawarichConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Set up binary sensors."""
    coordinator = entry.runtime_data
    async_add_entities([TrackingActiveSensor(coordinator), ServerSensor(coordinator), OnTripSensor(coordinator)])


class TrackingActiveSensor(DawarichEntity, BinarySensorEntity):
    """On while points keep arriving (watchdog for the tracking app)."""

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "tracking_active")

    @property
    def _stale(self) -> timedelta:
        return timedelta(hours=self.coordinator.config_entry.options.get(CONF_STALE_HOURS, DEFAULT_STALE_HOURS))

    @property
    def is_on(self) -> bool | None:
        point = self.coordinator.data.last_point
        if point is None:
            return False
        return dt_util.utcnow() - point["timestamp"] < self._stale or self.coordinator.data.stationary is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        point = self.coordinator.data.last_point
        return {
            "last_point": point["timestamp"].isoformat() if point else None,
            "threshold_hours": self._stale.total_seconds() / 3600,
            "stationary": self.coordinator.data.stationary is not None,
            "stationary_source": (self.coordinator.data.stationary or {}).get("source"),
        }


class ServerSensor(DawarichEntity, BinarySensorEntity):
    """Server reachable (stays available when the server is down)."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "server")

    @property
    def available(self) -> bool:
        return True

    @property
    def is_on(self) -> bool:
        return self.coordinator.last_update_success


def _jsonable(d: dict[str, Any], skip: tuple[str, ...] = ()) -> dict[str, Any]:
    return {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in d.items() if k not in skip}


class OnTripSensor(DawarichEntity, BinarySensorEntity):
    """On while you are more than the trip distance away from home."""

    _unrecorded_attributes = frozenset({"countries", "cities", "last_trip"})

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "on_trip")

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.trip is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        trip = self.coordinator.data.trip
        if trip is not None:
            return _jsonable(trip)
        trips = self.coordinator.data.trips
        return {"last_trip": _jsonable(trips[-1], ("countries", "cities"))} if trips else None
