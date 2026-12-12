"""Constants for Dawarich Companion."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "dawarich_companion"
MANUFACTURER: Final = "Dawarich"

CONF_VERIFY_SSL: Final = "verify_ssl"
CONF_SCAN_INTERVAL: Final = "scan_interval"
CONF_STALE_HOURS: Final = "stale_hours"
CONF_VISIT_DAYS: Final = "visit_days"

CONF_REPAIR_ON_STALE: Final = "repair_on_stale"
CONF_FORWARD_ENTITIES: Final = "forward_entities"
CONF_FORWARD_MIN_DISTANCE: Final = "forward_min_distance"

DEFAULT_REPAIR_ON_STALE: Final = True
DEFAULT_FORWARD_MIN_DISTANCE: Final = 30  # meters
CONF_PLACE_RADIUS: Final = "place_radius"
CONF_PRESENCE_ENTITY: Final = "presence_entity"
CONF_TRIP_DISTANCE: Final = "trip_distance"
DEFAULT_TRIP_DISTANCE: Final = 100  # km from home
CONF_AUTO_CONFIRM_ZONES: Final = "auto_confirm_zones"
DEFAULT_AUTO_CONFIRM_ZONES: Final = False
CONF_IMPORT_STATISTICS: Final = "import_statistics"
DEFAULT_IMPORT_STATISTICS: Final = True
STATIONARY_MIN_RADIUS: Final = 150  # metres; GPS noise of a phone lying still
DEFAULT_PLACE_RADIUS: Final = 100  # meters

VERSION: Final = "2026.12.11"
CARD_URL: Final = "/dawarich_companion/dawarich-timeline-card.js"
CARD_FILE: Final = "frontend/dawarich-timeline-card.js"
YEAR_CARD_URL: Final = "/dawarich_companion/dawarich-year-card.js"
YEAR_CARD_FILE: Final = "frontend/dawarich-year-card.js"
MAP_CARD_URL: Final = "/dawarich_companion/dawarich-map-card.js"
MAP_CARD_FILE: Final = "frontend/dawarich-map-card.js"

SERVICE_CREATE_NOTE: Final = "create_note"
SERVICE_CREATE_PLACE: Final = "create_place"

DEFAULT_SCAN_INTERVAL: Final = 10  # minutes
DEFAULT_STALE_HOURS: Final = 6
DEFAULT_VISIT_DAYS: Final = 7

MIN_SCAN_INTERVAL: Final = 2
MAX_SCAN_INTERVAL: Final = 120

ATTR_CONFIG_ENTRY_ID: Final = "config_entry_id"
ATTR_START: Final = "start"
ATTR_END: Final = "end"
ATTR_VISIT_ID: Final = "visit_id"
ATTR_NAME: Final = "name"
ATTR_STATUS: Final = "status"

SERVICE_GET_VISITS: Final = "get_visits"
SERVICE_GET_TRACKS: Final = "get_tracks"
SERVICE_SET_VISIT_STATUS: Final = "set_visit_status"
SERVICE_RENAME_VISIT: Final = "rename_visit"
SERVICE_REFRESH: Final = "refresh"
SERVICE_IMPORT_HISTORY: Final = "import_history"
SERVICE_SYNC_ZONES: Final = "sync_zones"
SERVICE_GET_DAILY_DISTANCE: Final = "get_daily_distance"
SERVICE_GET_YEAR: Final = "get_year"
SERVICE_INSTALL_SENTENCES: Final = "install_sentences"

EVENT_COMPANION: Final = "dawarich_companion_event"
EVENT_PLACE_TYPES: Final = ("arrived", "left")
EVENT_REGION_TYPES: Final = ("country_changed", "city_changed", "trip_started", "trip_ended")

VISIT_STATUSES: Final = ("suggested", "confirmed", "declined")
