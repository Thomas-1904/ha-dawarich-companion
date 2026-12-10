"""Event entities: arrivals, departures, new countries and cities."""

from __future__ import annotations

from homeassistant.components.event import EventEntity, EventEntityDescription
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import EVENT_PLACE_TYPES, EVENT_REGION_TYPES
from .coordinator import DawarichConfigEntry, DawarichCoordinator
from .entity import DawarichEntity

PARALLEL_UPDATES = 0

EVENTS = (
    EventEntityDescription(key="place", event_types=list(EVENT_PLACE_TYPES)),
    EventEntityDescription(key="region", event_types=list(EVENT_REGION_TYPES)),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: DawarichConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Set up event entities."""
    async_add_entities(DawarichEvent(entry.runtime_data, d) for d in EVENTS)


class DawarichEvent(DawarichEntity, EventEntity):
    """Fires when the coordinator detected a change since the last refresh."""

    def __init__(self, coordinator: DawarichCoordinator, description: EventEntityDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @callback
    def _handle_coordinator_update(self) -> None:
        fired = False
        for key, event_type, attrs in self.coordinator.data.events:
            if key == self.entity_description.key:
                self._trigger_event(event_type, attrs)
                fired = True
        if fired or not self.available:
            self.async_write_ha_state()
        else:
            super()._handle_coordinator_update()
