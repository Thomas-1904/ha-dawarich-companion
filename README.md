<p align="center"><img src="assets/logo.png" alt="Companion for Dawarich" width="420"></p>

<p align="center">
  <a href="https://hacs.xyz/"><img src="https://img.shields.io/badge/HACS-Custom-41BDF5.svg" alt="HACS"></a>
  <a href="https://github.com/Thomas-1904/ha-dawarich-companion/releases"><img src="https://img.shields.io/github/v/release/Thomas-1904/ha-dawarich-companion" alt="Release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/Thomas-1904/ha-dawarich-companion" alt="License"></a>
  <a href="https://github.com/Thomas-1904/ha-dawarich-companion/actions/workflows/validate.yml"><img src="https://github.com/Thomas-1904/ha-dawarich-companion/actions/workflows/validate.yml/badge.svg" alt="Validate"></a>
</p>

**Companion for Dawarich** is an unofficial, community-made Home Assistant integration for your
self-hosted [Dawarich](https://dawarich.app) server. It brings your location history into Home Assistant:
visits with real place names, a visits calendar, yearly and monthly distances, days per country,
a tracking watchdog, family locations, your newest photo – plus a ready-made timeline card.

> **Not affiliated with Dawarich.** Dawarich® is a registered EU trade mark of ZeitFlow UG (haftungsbeschränkt).
> This independent project only talks to the public Dawarich API and contains no Dawarich code or logos.
> 🇩🇪 [Deutsche Anleitung](README.de.md)

## Features

| | |
|---|---|
| **Sensors – totals** | Total distance, points, geocoded points, countries, cities |
| **Sensors – this year** | Distance this year (monthly values and yearly digest as attributes), distance this month, countries and cities this year, travel days, current and longest streak, top country (days per country as attribute) |
| **Sensors – live** | **Current place**, last point (time, position, battery, accuracy), current country, last visit (short place name), visits today (list as attribute), suggested visits, places |
| **Sensors – today** | **Distance today**, **last trip** (km, duration, mode as attributes) |
| **Tracking quality** | Points and largest gap in the last 24 h, rating *good / patchy / off* |
| **Events** | `event.*_place` (*arrived*, *left*) and `event.*_region` (*country_changed*, *city_changed*), also fired as `dawarich_companion_event` on the event bus |
| **Tracking watchdog** | Binary sensor *Tracking active* plus a **repair notice** when no point arrived for *n* hours |
| **Calendar** | Every visit as an event – usable in calendar cards and automations |
| **Device trackers** | Own position from Dawarich (off by default) and **family members** that share their location |
| **Image** | Newest photo from Immich / Photoprism through Dawarich |
| **Actions** | `get_visits`, `get_tracks` (with response), `set_visit_status`, `rename_visit`, `create_place`, `create_note`, `import_history` (fill gaps from the HA history), `sync_zones` (HA zones → Dawarich areas), `refresh` |
| **Forwarding** | Optionally send positions of Home Assistant trackers/persons to Dawarich |
| **Timeline card** | `custom:dawarich-timeline-card` is registered automatically – no extra resource needed |
| **Blueprints** | Tracking stopped · New country entered · Daily summary |
| **Diagnostics** | Raw API samples with coordinates, URL and key redacted |

Endpoints your server does not offer (e.g. photos without Immich) are detected and skipped.
Every Dawarich account (each family member with their own API key) is added as its own entry.

## Requirements

- Dawarich server with API access (tested with 1.2x). Place names need reverse geocoding in Dawarich.
- Home Assistant **2026.3** or newer.
- A tracking app that sends points to Dawarich often enough (e.g. the Dawarich app with distance filter 50 m, time filter 1 min) – visit detection needs several points per stay.

## Installation

### Marketplace / HACS
1. Marketplace (HACS on older versions) → ⋮ → *Add from link* / *Custom repositories* → `https://github.com/Thomas-1904/ha-dawarich-companion`, type *Integration*.
2. Install **Companion for Dawarich**, restart Home Assistant.
3. *Settings → Devices & services → Add integration → Companion for Dawarich*.

### Manual
Download `dawarich_companion.zip` from the latest release, unpack it into `config/custom_components/dawarich_companion` and restart.

## Configuration

| Field | |
|---|---|
| Server URL | e.g. `http://192.168.1.10:3000` |
| API key | Dawarich → *Account* |
| Verify SSL | off for self-signed certificates |

Server, key and SSL can be changed later with *⋮ → Reconfigure*.

**Options:** update interval (10 min), tracking alarm after (6 h), repair notice on/off, days of visits for the sensors (7),
place radius for *Current place* (100 m), trackers to forward to Dawarich and their minimum distance (30 m). Insights, residency, digest, places and photos refresh hourly.

> Forwarding: do not forward a device that already sends to Dawarich through an app or another integration.

## Timeline card

```yaml
type: custom:dawarich-timeline-card
title: My day            # optional
days: 7                  # 1–14
show_tracks: true        # routes and km between visits
config_entry_id: …       # only with more than one account
```

Tap a suggested visit to confirm or decline it.

## Actions

```yaml
action: dawarich_companion.get_visits
data:
  start: "2026-12-09 00:00:00"
  end: "2026-12-09 23:59:59"
response_variable: result   # result.visits[] → id, name, short_name, status, start, end, duration_min, latitude, longitude, city, country
```

```yaml
action: dawarich_companion.create_note
data:
  title: Great restaurant
  entity_id: person.me       # or latitude/longitude; default is the newest Dawarich point
```

From your own cards: `hass.callWS({type: "call_service", domain: "dawarich_companion", service: "get_visits", service_data: {...}, return_response: true})`.

```yaml
action: dawarich_companion.import_history   # fill a gap, max. 31 days per call
data:
  entity_id: [person.me]
  start: "2026-10-26 00:00:00"
  end: "2026-11-20 00:00:00"
  min_distance: 30
response_variable: result   # positions_found, points_sent
```

`sync_zones` creates a Dawarich area for every Home Assistant zone that does not exist there yet (matched by name, passive zones skipped).

## Events

```yaml
triggers:
  - trigger: state
    entity_id: event.dawarich_place   # your place event entity
    not_from: unavailable
conditions:
  - condition: state
    entity_id: event.dawarich_place
    attribute: event_type
    state: arrived
actions:
  - action: notify.mobile_app_phone
    data:
      message: "Arrived at {{ state_attr('event.dawarich_place', 'place') }}"
```

Events are derived by comparing two refreshes, so they arrive with the update interval and Dawarich's own visit detection.
Nothing fires on the first refresh after a restart. *Current place* uses an open visit first, otherwise the nearest known place within the radius.

## Blueprints

Import from `blueprints/automation/dawarich_companion/`:
[tracking_stopped](blueprints/automation/dawarich_companion/tracking_stopped.yaml) ·
[new_country](blueprints/automation/dawarich_companion/new_country.yaml) ·
[daily_summary](blueprints/automation/dawarich_companion/daily_summary.yaml)

## Notes

- Only the documented Dawarich API `/api/v1` (the Dawarich project's Swagger specification) is used; that specification is the reference.
- **Experimental:** family locations, photos and forwarding of trackers – these endpoints are only loosely documented. Forwarding is off by default; family and photos switch themselves off when the server does not offer them.
- On `429` the integration honours `Retry-After`. Default interval 10 minutes, hourly data once an hour.
- Minimum server version: 1.0 (repair notice for older servers).

## Troubleshooting

- *Tracking quality* is *patchy* or *off*: check the tracking app (battery optimisation off, distance filter ≈ 50 m, time filter ≈ 1 min).
- No place names: enable reverse geocoding in Dawarich.
- Entities unavailable: *Settings → Devices & services → Companion for Dawarich → ⋮ → Download diagnostics* and attach the file to an issue (URL, key and coordinates are redacted).

## Known limitations

- Polling only – Dawarich has no push channel. Visits appear when Dawarich has detected them.
- Distance today and last trip need Dawarich *tracks*; older servers without tracks leave them unavailable.
- `import_history` only covers what the Home Assistant recorder still keeps.

## Removal

*Settings → Devices & services → Companion for Dawarich → ⋮ → Delete*, then remove it in the Marketplace/HACS. Data in Dawarich is not touched.

## Privacy

Location history is personal data. Only add accounts of people who agreed to it.
Positions in sensor attributes are stored by the Home Assistant recorder like any other state – exclude entities if you do not want that.

## Versioning

Releases follow Home Assistant's scheme `YEAR.MONTH.PATCH` (e.g. `2026.12.0`). All changes are listed in the [changelog](CHANGELOG.md).
Releases are published by the *Publish release* workflow (see `.github/workflows/publish.yml`).

## Maintenance

This is a hobby project, maintained in my free time as time and interest allow.
Issues and pull requests are welcome, but there is no guaranteed response time or support.

The integration was developed with AI assistance (Claude by Anthropic). Concept, requirements, testing and
maintenance are done by the author, Thomas-1904. Changes are reviewed and covered by automated tests,
and I use the integration every day with my own Dawarich server.

## License

MIT – see [LICENSE](LICENSE). Dawarich itself is a separate project with its own license (AGPL-3.0).
The icon and logo are an original design made for this integration and are not the Dawarich logo.
