"""Forward positions of Home Assistant trackers to Dawarich (optional)."""

from __future__ import annotations

from datetime import datetime, timedelta
import logging

from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util import dt as dt_util
from homeassistant.util.location import distance

from .api import DawarichClient, DawarichError
from .parsing import as_float, as_int, overland_feature

_LOGGER = logging.getLogger(__name__)

HEARTBEAT = timedelta(minutes=15)


class PointForwarder:
    """Send a point whenever a tracked entity moved far enough (or every 15 min)."""

    def __init__(self, hass: HomeAssistant, client: DawarichClient, entity_ids: list[str], min_distance: float) -> None:
        self.hass = hass
        self.client = client
        self.entity_ids = entity_ids
        self.min_distance = min_distance
        self._last: dict[str, tuple[float, float, datetime]] = {}
        self.sent = 0
        self.failed = 0

    @callback
    def async_start(self):
        """Start listening; returns the unsubscribe callback."""
        return async_track_state_change_event(self.hass, self.entity_ids, self._changed)

    @callback
    def _changed(self, event: Event[EventStateChangedData]) -> None:
        state = event.data["new_state"]
        if state is None:
            return
        attrs = state.attributes
        lat, lon = as_float(attrs.get("latitude")), as_float(attrs.get("longitude"))
        if lat is None or lon is None:
            return
        now = dt_util.utcnow()
        last = self._last.get(state.entity_id)
        if last is not None:
            moved = distance(last[0], last[1], lat, lon) or 0
            if moved < self.min_distance and now - last[2] < HEARTBEAT:
                return
        self._last[state.entity_id] = (lat, lon, now)
        feature = overland_feature(
            lat,
            lon,
            state.last_updated,
            device_id=state.entity_id,
            accuracy=as_float(attrs.get("gps_accuracy")),
            altitude=as_float(attrs.get("altitude")),
            speed=as_float(attrs.get("speed")),
            battery=as_int(attrs.get("battery_level")),
        )
        self.hass.async_create_task(self._send(feature), eager_start=True)

    async def _send(self, feature: dict) -> None:
        try:
            await self.client.send_points([feature])
            self.sent += 1
        except DawarichError as err:
            self.failed += 1
            _LOGGER.warning("Could not forward point to Dawarich: %s", err)
