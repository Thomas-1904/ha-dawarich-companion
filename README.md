<p align="center">
  <img src="assets/logo.png" alt="Companion for Dawarich" width="420">
</p>

<h1 align="center">Companion for Dawarich</h1>

<p align="center">
  <em>Unofficial community integration – not affiliated with the Dawarich project.<br>
  <a href="README.de.md">Deutsch</a></em>
</p>

<p align="center">
  <a href="https://github.com/Thomas-1904/ha-dawarich-companion/releases"><img alt="Release" src="https://img.shields.io/github/v/release/Thomas-1904/ha-dawarich-companion?color=0f766e"></a>
  <a href="https://hacs.xyz"><img alt="HACS / Marketplace" src="https://img.shields.io/badge/HACS%20%2F%20Marketplace-Custom-0f766e"></a>
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/github/license/Thomas-1904/ha-dawarich-companion?color=0f766e"></a>
  <a href="https://github.com/Thomas-1904/ha-dawarich-companion/actions/workflows/validate.yml"><img alt="Validate" src="https://github.com/Thomas-1904/ha-dawarich-companion/actions/workflows/validate.yml/badge.svg"></a>
</p>

Brings your self-hosted location history from [Dawarich](https://dawarich.app) into Home Assistant: where you are right now, the places you visited with real names, today's distance, yearly statistics, days per country, a watchdog for your tracking app – plus events for automations and a ready-made timeline card.

The integration talks to Dawarich **only through its public REST API (`/api/v1`)** with your personal API key. It reads your data and, where you ask it to, writes visits, places, notes and points back – nothing else. Dawarich stays the source of truth. Questions about this integration go to this repository, not to the Dawarich project.

> Dawarich® is a registered EU trade mark of ZeitFlow UG (haftungsbeschränkt). This independent project contains no Dawarich code or logos.

<p align="center">
  <a href="assets/screenshots/readme-showcase.png"><img src="assets/screenshots/readme-showcase.png" alt="Timeline and year in review cards" width="100%"></a>
</p>
<p align="center"><sub>Timeline · Year in review light · dark — demo data</sub></p>

**Contents:** [Highlights](#highlights) · [Requirements](#requirements) · [Installation](#installation) · [Entities](#entities) · [Options](#options) · [How data is updated](#how-data-is-updated) · [Timeline card](#timeline-card) · [Actions](#actions) · [Events](#events) · [Blueprints](#blueprints) · [Voice assistant (Assist)](#voice-assistant-assist) · [Troubleshooting](#troubleshooting) · [Diagnostics](#diagnostics) · [Removal](#removal) · [Known limitations](#known-limitations) · [Versioning](#versioning) · [Maintenance](#maintenance) · [License](#license)

## Highlights

- 📍 **Current place** – from an open visit in Dawarich, otherwise the nearest known place
- 🗓️ **Visits** with real place names as sensors and as a calendar; confirm, decline or rename them from Home Assistant
- 🚗 **Today** – distance today and your last trip with duration and mode
- 🌍 **Statistics** – total, this year and this month; countries, cities, days per country, streaks
- 🩺 **Tracking watchdog** – quality rating, largest gap, and a repair notice when your tracking app stops sending
- 🔔 **Events** – arrived / left a place, country or city changed – for your own automations
- 🧩 **Two cards** included, registered automatically: a day *timeline* and a *year in review* (stats, months, heatmap, passport, travel modes, records, on this day)
- 🗓️ **Every year since your first point** – year review, all-time records and *on this day* in earlier years
- ↩️ **Fill gaps** – send positions from Home Assistant's history to Dawarich

## Requirements

- Dawarich with API access, **1.0 or newer** (tested with 1.22). Place names need reverse geocoding to be enabled in Dawarich.
- Home Assistant **2026.3** or newer.
- A tracking app that sends points often enough – e.g. the Dawarich app with distance filter ≈ 50 m and time filter ≈ 1 min. Visit detection needs several points per stay.

## Installation

**Marketplace (Home Assistant 2026.11 and newer):** Settings → Marketplace → ⋮ → *Add from link* → `https://github.com/Thomas-1904/ha-dawarich-companion` → install *Companion for Dawarich* → restart Home Assistant.

**HACS (Home Assistant 2026.10 and older):** HACS → ⋮ → *Custom repositories* → the URL above, type *Integration* → install → restart Home Assistant.

**Manual:** download `dawarich_companion.zip` from the latest [release](https://github.com/Thomas-1904/ha-dawarich-companion/releases), unpack it to `/config/custom_components/dawarich_companion`, restart Home Assistant.

Then: Settings → Devices & services → Add integration → **Companion for Dawarich**, enter the server URL (e.g. `http://192.168.1.10:3000`) and your API key (Dawarich → *Account*). Untick *Verify SSL certificate* only for self-signed certificates. If the key changes, Home Assistant asks for the new one (re-authentication); URL, key and SSL can be changed any time under ⋮ → *Reconfigure*.

Each Dawarich account (e.g. each family member with their own key) is added as its own entry.

## Entities

| Group | Entities |
|---|---|
| Now | *Current place* (with source visit/place, since, distance), *Current country* (with city), *Last point* (time; battery, accuracy, speed as attributes), *Location* tracker (off by default) |
| Visits | *Last visit*, *Visits today* (list as attribute), *Suggested visits*, *Places*, calendar *Visits* |
| Today | *Distance today*, *Last trip* (start, end, duration, mode as attributes) |
| Tracking | *Tracking active* (binary), *Tracking quality* (good / patchy / stationary / off), *Points (24 h)*, *Largest gap (24 h)* |
| Statistics | *Total distance* (km, countries and cities per year and all-time records as attributes), *Points tracked*, *Geocoded points*, *Countries visited*, *Cities visited*, *Distance this year* (monthly values and yearly digest as attributes), *Distance this month*, *Countries this year*, *Cities this year*, *Days with movement this year*, *Current streak*, *Longest streak*, *Top country this year* (days per country as attribute) |
| On this day | *On this day* – where you were on today's date in earlier years (all years as attribute, refreshed once a day) |
| Events | *Place* (arrived, left), *Country & city* (country_changed, city_changed) |
| Experimental | *Family* trackers for members who share their location, *Latest photo* (Immich / Photoprism through Dawarich) |
| Diagnostic | *Server* (connectivity), *Server version* |

Features your server does not offer (e.g. family or photos) are detected and switched off automatically.

Country names are shown in Home Assistant's language, whatever language Dawarich stored them in ("Germany" and "Deutschland" are the same country); `country_code` and `flag` are available as attributes.

## Options

Settings → Devices & services → Companion for Dawarich → *Configure*:

- **Update interval** in minutes (default 10, 2–120).
- **Tracking alarm after** hours without a new point (default 6) and **repair notice** on/off.
- **Still-there check** *(optional)*: a person or device tracker from Home Assistant. While it reports a position near the last Dawarich point, a long gap counts as *standing still* – *Tracking active* stays on, *Tracking quality* shows *stationary* and no repair notice appears. Without it, a Dawarich visit that is still open or ends with the last point has the same effect for up to 24 hours.
- **Days of visits** the visit sensors look back (default 7).
- **Place radius** for *Current place* (default 100 m).
- **Send these trackers to Dawarich** *(experimental, off by default)* and the **minimum distance** between sent points (default 30 m). Do not forward a device that already sends to Dawarich through an app.

## How data is updated

- **Every update interval:** statistics, newest point, visits, tracks of today and yesterday, family locations.
- **Every 30 minutes:** the points of the last 24 hours (slim) for the tracking quality.
- **Every hour:** residency, insights, digest, places, photos.
- On `429` the integration waits as long as Dawarich asks (`Retry-After`). Endpoints that answer `404` are not asked again until the next restart.
- Dawarich has no push channel – everything is polling.

## Timeline card

```yaml
type: custom:dawarich-timeline-card
title: My day            # optional
days: 7                  # 1–14
show_tracks: true        # trips and km between visits
config_entry_id: …       # only with more than one account
```

Tap a suggested visit to confirm or decline it.

## Year in review card

<p align="center"><sub>Full card: <a href="assets/screenshots/readme-year-card.png">light</a> · <a href="assets/screenshots/readme-year-card-dark.png">dark</a></sub></p>

```yaml
type: custom:dawarich-year-card
title: My year            # optional
year: 2025                # optional, default: this year
show_year_picker: true    # switch between all years with data
sections: [summary, months, heatmap, passport, travel, records, on_this_day]
config_entry_id: …        # only with more than one account
```

Follows your theme (light and dark). Use `sections` to build smaller cards, e.g. only `[passport]`.

## Actions

| Action | What it does |
|---|---|
| `get_visits` | Visits in a period (response: id, name, short_name, status, start, end, duration_min, position, city, country) |
| `get_tracks` | Trips in a period (response with `distance_km`, duration, mode, coordinates) |
| `set_visit_status` · `rename_visit` | Confirm / decline a visit, give it a name |
| `create_place` · `create_note` | New place; note at a position (entity, coordinates or the newest point) |
| `import_history` | Send positions of trackers/persons from Home Assistant's history to Dawarich – fills gaps, max. 31 days per call |
| `sync_zones` | Create a Dawarich area for every Home Assistant zone that does not exist there yet (by name, passive zones skipped) |
| `get_year` | Everything about one year: distance, countries with days, months, daily distance, first visits, travel modes, top places, records, on this day and the list of all years |
| `get_daily_distance` | Distance per day and per month of a year – for heatmaps and charts (from Dawarich insights) |
| `refresh` | Refresh now, including the hourly data |

```yaml
action: dawarich_companion.import_history
data:
  entity_id: [person.me]
  start: "2026-10-26 00:00:00"
  end: "2026-11-20 00:00:00"
response_variable: result   # positions_found, points_sent
```

From your own cards: `hass.callWS({type: "call_service", domain: "dawarich_companion", service: "get_visits", service_data: {...}, return_response: true})`.

## Events

- Event entity *Place*: `arrived` / `left` with `place`, `full_name`, `source` (visit or place).
- Event entity *Country & city*: `country_changed` with `country`, `country_code`, `previous`, `first_this_year`; `city_changed` with `city`, `previous`, `country`.
- The same events are fired on the event bus as `dawarich_companion_event` (`kind`, `type` plus the fields above).
- Events come from comparing two updates, so they arrive with the update interval and Dawarich's own visit detection. Nothing fires on the first update after a restart. Countries are compared by ISO code where Dawarich provides it.

## Blueprints

| Blueprint | Import |
|---|---|
| Tracking stopped – notify when no point arrived for the alarm time, and when it works again | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FThomas-1904%2Fha-dawarich-companion%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fdawarich_companion%2Ftracking_stopped.yaml) |
| New country – notify on a country change, optionally only for countries not visited this year | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FThomas-1904%2Fha-dawarich-companion%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fdawarich_companion%2Fnew_country.yaml) |
| Confirm suggested visits – each suggestion arrives with *Confirm* / *Decline* buttons, your answer goes back to Dawarich | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FThomas-1904%2Fha-dawarich-companion%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fdawarich_companion%2Fconfirm_visits.yaml) |
| Daily summary – the places of the day as a notification | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FThomas-1904%2Fha-dawarich-companion%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fdawarich_companion%2Fdaily_summary.yaml) |

## Voice assistant (Assist)

Expose the sensors you want (Settings → Voice assistants → Expose). With an AI conversation agent, questions such as "Where am I?" (*Current place*), "How far did I drive today?" (*Distance today*) or "Where was I on Saturday?" (calendar *Visits*) work out of the box.

## Troubleshooting

- **Tracking quality patchy or off:** check the tracking app – battery optimisation off, distance filter ≈ 50 m, time filter ≈ 1 min. Stays at a detected visit do not count as gaps. If tracking turns *off* while you just did not move (holiday, sick day), set the **Still-there check** option.
- **No place names / Current place empty:** enable reverse geocoding in Dawarich; generic places (*Unknown*, *Searched Address*) are ignored.
- **Setup fails with "cannot connect":** check the URL (with port) and, for self-signed certificates, untick *Verify SSL certificate*.
- **Repair notice "server too old":** update Dawarich.
- **Entities unavailable:** see the log and the diagnostics below.

## Diagnostics

Settings → Devices & services → Companion for Dawarich → ⋮ → *Download diagnostics*. The file contains the setup, the Dawarich version, which endpoints respond and short samples of each response. API key, URL, title, coordinates, addresses and place names are redacted. Please attach it to bug reports.

## Removal

Delete the integration under Settings → Devices & services, then remove it in the Marketplace / HACS (or delete `custom_components/dawarich_companion`). Your data in Dawarich is not touched; areas, places or notes created through the integration stay there.

## Known limitations

- Tested with one Dawarich instance (1.22, Docker) and one account. Several accounts should work but are untested.
- **Experimental:** family locations, photos and forwarding of trackers – these endpoints are only loosely documented.
- Distance today and last trip need Dawarich *tracks*; on servers without tracks they stay unavailable.
- `import_history` only covers what Home Assistant's recorder still keeps.

## Versioning

Releases follow Home Assistant's scheme `YEAR.MONTH.PATCH` (e.g. `2026.12.1`). All changes are listed in the [changelog](CHANGELOG.md). Releases are built by the *Publish release* workflow.

## Maintenance

This is a hobby project, maintained in my spare time as time and interest allow. Issues and pull requests are welcome, but there is no guaranteed response time or support.

This integration was developed with AI assistance (Claude by Anthropic). Concept, requirements, testing and maintenance are by Thomas-1904. Changes are reviewed and covered by automated tests, and the integration is in daily use with the author's own Dawarich server. A weekly automated check compares the endpoints it uses with the API description of the newest Dawarich release and reports differences as an issue.

## License

MIT – see [LICENSE](LICENSE). Dawarich itself is a separate project with its own license (AGPL-3.0). The icon and logo are an original design for this integration.
