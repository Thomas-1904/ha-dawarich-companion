"""Forward positions of Home Assistant trackers to Dawarich (optional)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, State, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util import dt as dt_util
from homeassistant.util.location import distance

from .api import DawarichClient, DawarichError
from .const import DOMAIN
from .parsing import forward_point, overland_feature

_LOGGER = logging.getLogger(__name__)

HEARTBEAT = timedelta(minutes=15)


class PointForwarder:
    """Send a point whenever a tracked entity moved far enough (or every 15 min).

    Keeps a status per tracker for the *Forwarding* sensor and raises a repair notice while a
    tracker is unavailable.
    """

    def __init__(
        self, hass: HomeAssistant, client: DawarichClient, entity_ids: list[str], min_distance: float, entry_id: str = ""
    ) -> None:
        self.hass = hass
        self.client = client
        self.entity_ids = entity_ids
        self.min_distance = min_distance
        self.entry_id = entry_id
        self._last: dict[str, tuple[float, float, datetime]] = {}
        self.sent = 0
        self.failed = 0
        self.status: dict[str, dict[str, Any]] = {e: {"result": "waiting", "sent": 0, "failed": 0} for e in entity_ids}
        self._listeners: list[Callable[[], None]] = []
        self._warned_no_location: set[str] = set()

    @callback
    def async_add_listener(self, update: Callable[[], None]) -> Callable[[], None]:
        """Call ``update`` whenever a tracker's status changed; returns the remove callback."""
        self._listeners.append(update)
        return lambda: self._listeners.remove(update)

    def _notify(self) -> None:
        for update in list(self._listeners):
            update()

    @callback
    def async_start(self) -> Callable[[], None]:
        """Start listening; returns the unsubscribe callback."""
        for entity_id in self.entity_ids:
            if (state := self.hass.states.get(entity_id)) is not None:
                self._check_available(entity_id, state)
        unsub = async_track_state_change_event(self.hass, self.entity_ids, self._changed)

        @callback
        def stop() -> None:
            unsub()
            for entity_id in self.entity_ids:  # a tracker taken off the list must not leave its notice behind
                ir.async_delete_issue(self.hass, DOMAIN, self._issue_id(entity_id))

        return stop

    def _issue_id(self, entity_id: str) -> str:
        return f"forward_unavailable_{self.entry_id}_{entity_id}"

    def _check_available(self, entity_id: str, state: State | None) -> bool:
        """Raise or clear the repair notice; True when the tracker can be used."""
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            if self.status[entity_id].get("result") != "unavailable":
                ir.async_create_issue(
                    self.hass,
                    DOMAIN,
                    self._issue_id(entity_id),
                    is_fixable=False,
                    severity=ir.IssueSeverity.WARNING,
                    translation_key="forward_unavailable",
                    translation_placeholders={"entity": entity_id},
                )
                self.status[entity_id]["result"] = "unavailable"
                self._notify()
            return False
        if self.status[entity_id].get("result") == "unavailable":
            ir.async_delete_issue(self.hass, DOMAIN, self._issue_id(entity_id))
            self.status[entity_id]["result"] = "waiting"
            self._notify()
        return True

    @callback
    def _changed(self, event: Event[EventStateChangedData]) -> None:
        entity_id = event.data["entity_id"]
        state = event.data["new_state"]
        if not self._check_available(entity_id, state):
            return
        assert state is not None
        now = dt_util.utcnow()
        point = forward_point(dict(state.attributes), state.last_updated, now)
        if point is None:
            if entity_id not in self._warned_no_location:
                self._warned_no_location.add(entity_id)
                _LOGGER.warning(
                    "%s reports no coordinates (source %s) – choose a GPS tracker to send positions to Dawarich",
                    entity_id,
                    state.attributes.get("source_type", "?"),
                )
            if self.status[entity_id].get("result") != "no_location":
                self.status[entity_id]["result"] = "no_location"
                self._notify()
            return
        last = self._last.get(entity_id)
        if last is not None:
            moved = distance(last[0], last[1], point["latitude"], point["longitude"]) or 0
            if moved < self.min_distance and now - last[2] < HEARTBEAT:
                return
        self._last[entity_id] = (point["latitude"], point["longitude"], now)
        feature = overland_feature(
            point["latitude"],
            point["longitude"],
            point["when"],
            device_id=entity_id,
            accuracy=point["accuracy"],
            altitude=point["altitude"],
            speed=point["speed"],
            battery=point["battery"],
            vertical_accuracy=point["vertical_accuracy"],
        )
        self.hass.async_create_task(self._send(entity_id, feature), eager_start=True)

    async def _send(self, entity_id: str, feature: dict) -> None:
        status = self.status[entity_id]
        try:
            await self.client.send_points([feature])
        except DawarichError as err:
            self.failed += 1
            status.update(result="error", failed=status["failed"] + 1, error=str(err), last_error=dt_util.utcnow())
            _LOGGER.warning("Could not forward point of %s to Dawarich: %s", entity_id, err)
        else:
            self.sent += 1
            status.update(result="ok", sent=status["sent"] + 1, last_sent=dt_util.utcnow(), error=None)
        self._notify()

    @property
    def overall(self) -> str:
        """ok / error / unavailable / no_location / waiting – the worst tracker wins."""
        results = [s["result"] for s in self.status.values()]
        for result in ("error", "unavailable", "no_location", "ok"):
            if result in results:
                return result
        return "waiting"
