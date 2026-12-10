# Changelog

All notable changes. Versions follow Home Assistant: `YEAR.MONTH.PATCH`.

## Unreleased

## 2026.12.1 – 2026-12-10

### Fixed
- Current country and city now also come from Dawarich's reverse geocoding (`country_name`, `geodata`) – was empty on Dawarich 1.22.
- Track distance and duration are always read as metres and seconds (short trips were shown wrong).
- Visit names prefer Dawarich's display name; generic places (*Unknown*, *Searched Address*) are ignored for *Current place*.
- Battery of trackers moved to the `battery` attribute (the `battery_level` property is deprecated in Home Assistant).
- `get_tracks` returns `distance_km`. *Travel days* renamed to *Days with movement* (it counts days with any movement).

## 2026.12.0 – 2026-12-10
First release.
- Current place (open visit or nearest known place within a radius), distance today, last trip.
- Tracking quality: points and largest gap in the last 24 h, rating good / patchy / off.
- Event entities *place* (arrived, left) and *region* (country_changed, city_changed), also on the event bus.
- Actions `import_history` (fill gaps from the Home Assistant history) and `sync_zones` (zones → Dawarich areas).
- Reconfigure flow, quality-scale self-assessment, config flow tests.
- Honours `Retry-After` on 429, repair notice for servers older than 1.0, translated errors.
- Config flow (URL, API key, SSL), reauth, options; one entry per Dawarich account.
- Sensors: totals, this year / this month, travel days, streaks, top country with days per country,
  last point, current country, last visit, visits today, suggested visits, places, server version.
- Binary sensors: tracking active (watchdog), server. Repair notice when tracking stops.
- Calendar with every visit, device tracker (own position, off by default), family members that share their location.
- Image entity with the newest photo (Immich / Photoprism through Dawarich).
- Actions: get_visits, get_tracks, set_visit_status, rename_visit, create_place, create_note, refresh.
- Optional forwarding of Home Assistant trackers/persons to Dawarich.
- Bundled Lovelace card `custom:dawarich-timeline-card`.
- Blueprints: tracking stopped, new country entered, daily summary.
- Diagnostics with raw API samples. English and German.
