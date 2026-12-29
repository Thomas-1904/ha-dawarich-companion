# Changelog

All notable changes. Versions follow Home Assistant: `YEAR.MONTH.PATCH`.

✨ new · 🔧 changed · 🐛 fixed · 🧰 maintenance · 📖 documentation

## Unreleased

## 2026.12.14 – 2026-12-29

### 🐛 Fixed
- **API key in the log:** if the server answered a photo thumbnail with an error, the debug log contained the request address including the API key. Error messages and tracebacks now keep only the status. If you shared a debug log publicly, create a new API key in Dawarich.
- **Diagnostics with personal data:** user IDs, the complete geocoder answer, encoded track lines, device IDs, photo file names and the server name in connection errors are now redacted as well.
- **Edited Assist sentences** are no longer overwritten at the next start. Only files that are exactly as the integration installed them are refreshed after an update.
- **Warning at startup:** Home Assistant logged a *blocking call to scandir*, because the integration read the folder with the Assist sentences in the event loop. The languages are now a fixed list.
- **Logo size:** the logos were a few pixels lower than Home Assistant asks for; they are now 128 and 256 pixels high.

## 2026.12.13 – 2026-12-23

### 🔧 Changed
- **Year card, flights:** the list shows city names (e.g. *Hurghada ✈ Düsseldorf*) instead of airport codes; the codes move to the line below. The year review has the short airport names as `from_name` / `to_name`.
- **Endpoints your server or plan does not offer** are asked again once a day instead of only after a restart, so a Dawarich update or a plan change is noticed by itself.
- **Rate limit (Dawarich Cloud):** after a 429 the integration waits as long as the server asks instead of sending the remaining requests anyway.
- **Import history** reads time, speed, battery and accuracy the same way as forwarding does (including OwnTracks `velocity` in km/h).

### 🐛 Fixed
- **False *tracking stopped* after coming home:** tracking apps go to sleep on arrival and upload the last minutes with the next move, so the newest point is often still a few streets or kilometres away. If the *Still-there check* entity has been staying in one place since at most an hour after that point, this now counts as standing still. Leaving that place without new points still raises the alarm.
- **Tracking quality:** hours in which the *Still-there check* entity did not move are no longer a gap once new points arrive.
- **Tracking quality with many points:** only the newest 2,000 points of the last 24 hours were read, so frequent tracking looked like a gap. Now all are read, in Dawarich's compact format.
- **CO₂ and travel modes at the turn of the year:** while Dawarich has no digest for the new year, the integration stopped asking until the next restart. Now the values appear as soon as the digest exists.
- **Dawarich Cloud Lite:** an endpoint that needs a higher plan (403) no longer asks for a new API key; only that feature is skipped.
- **Get tracks** returned at most 100 tracks, silently dropping the oldest of a longer period. Now it returns all of them.
- **Distance statistics:** if one year could not be loaded, the import left it out and the running total dropped. Now the import waits and tries again.
- **Long trips:** countries, cities and the farthest point of the first days were lost once a trip had more than 10,000 points.
- **Create note** without a text always failed, because Dawarich requires one. The title is now used as the text.
- **Latest photo:** the time was off by your UTC offset (Immich labels local time as UTC); photos just after midnight could count for the wrong day.
- **Visits without a place** now have coordinates (the centre of the recorded points), so they appear on the map card and can be confirmed by zone.
- **Error messages** of actions include the reason Dawarich gives.
- **Visits calendar, timeline and map card:** a stay that began the evening before was missing on the next day. Unnamed visits are called *Visit* in English instead of *Besuch*.
- **Setup:** an address that is not a Dawarich server is now reported as such; before, a web page could be accepted or end in an unknown error.
- **Sending through a redirect** (e.g. `http://` to `https://`) looked successful although nothing was stored. It is now reported as an error.
- **Repair notices** of a forwarded tracker disappear when you take it off the list, and removing the account cleans up its stored data.

### 🧰 Maintenance
- Checked against Dawarich 1.26.1 and Home Assistant 2026.12.3. New tests for the API client, plan limits, the turn of the year and arrivals.

## 2026.12.12 – 2026-12-14

### ✨ Added
- **Flights from AirTrail:** flights Dawarich syncs from your AirTrail instance now count as trips – in *Distance today*, *Last trip* (mode *flying*, new attribute `flight` with route, airline and flight number) and the map card (drawn as an arc, tooltip with the route). Tracks recorded during a flight are not counted twice, and the time in the air is no longer a gap for *Tracking quality*. *CO₂ this year* and the year review use the real flight distances instead of a guess from the time in the air (attribute `by_mode.flying.flights` = number of flights), and the year review lists the year's flights (`flights`). The year card has a new section **Flights** (route, date, flight number, distance, CO₂). Uses Dawarich's `/api/v1/flights`; servers without it simply skip flights.
- **Repair notice when the *Still-there check* entity gives no position** (no coordinates or not updated for longer than the stale time, for over an hour) – for example a Find My Device tracker that lost its location. Before, standing still could then not be confirmed and a phone lying still at home raised a false *tracking stopped* notice.

### 🔧 Changed
- **Year card, section *How you travel* reworked:** travel modes and the CO₂ split as labelled rows with bars instead of one coloured strip with a legend, small headings for time of day, CO₂ and places.

## 2026.12.11 – 2026-12-12

### ✨ Added
- **Update entity *Dawarich server*:** shows when a newer Dawarich release is available, with release notes and a link (checked twice a day on GitHub). Display only – updating Dawarich stays with you. Disable the entity to turn the check off.

### 🐛 Fixed
- **Forwarded speed from OwnTracks was 3.6× too high:** `velocity` (km/h) is now converted to m/s; `speed` (m/s) is used as is and takes precedence.

## 2026.12.10 – 2026-12-12

### ✨ Added
- **Forwarding status:** a diagnostic sensor *Forwarding* (only when trackers are forwarded) shows per tracker whether the last send worked (ok / error / tracker unavailable / no coordinates), with counts and the last error.
- **Repair notice** while a forwarded tracker is unavailable – it disappears by itself when the tracker is back. Trackers without coordinates (router or Wi-Fi based) are named in the log once.

### 🔧 Changed
- **Forwarded points use the time the tracker measured them** (`last_seen`, `last_timestamp`, `timestamp` – ISO or Unix time, if plausible) instead of the moment Home Assistant received the state, so late-reporting trackers land at the right time.
- **More values are forwarded:** vertical accuracy, and battery and speed also from the attribute names `battery` and `velocity` some trackers use.
- **Assist sentences stay up to date:** after an update, sentence files you installed with *Install Assist sentences* are refreshed automatically (and Assist reloaded). Nothing is created if you never installed them.
- **Map card:** a day without routes or visits shows your last known position instead of Home Assistant's home location.

## 2026.12.9 – 2026-12-11

### ✨ Added
- **Install Assist sentences** action (`install_sentences`, admins only): copies the ready-made sentences to `custom_sentences` and reloads Assist – no manual file copying, no restart. The sentence files moved into the integration (`custom_components/dawarich_companion/sentences`).
- *Upload delay* keeps its last value across restarts and reloads (stored with the trips).
- **Year card:** new option `header: false` hides the heading row, and the **map card** hides its title with `title: ""` (the day navigation stays) – to place the cards under your own headings.

### 🐛 Fixed
- **Map card** still opened on Home Assistant's home location with the new map engine of the Home Assistant frontend: it now asks the map to fit the day's routes and visits, and always uses the full card width. Should fitting be unavailable, it centres on the day's last position instead of your home.

## 2026.12.8 – 2026-12-11

### 🐛 Fixed
- **Map card** opened on Home Assistant's home location instead of the day's routes, and did not use the full card width.

## 2026.12.7 – 2026-12-11

### 🐛 Fixed
- The *Trips* calendar showed a trip in progress as already over (state off): it now runs until the end of today and moves on every day.
- *Tracking quality* rated a day *patchy* while you were known to be standing still at the last point: that time no longer counts as a gap.

### 📖 Documentation
- README: screenshot of the travel section with the CO₂ estimate (light and dark).

## 2026.12.6 – 2026-12-11

### ✨ Added
- **Standing still is no longer "tracking off".** Tracking apps with a distance filter send nothing while the phone does not move – a quiet day at the hotel used to switch *Tracking active* off and raise the repair notice. *Tracking quality* now has the state **stationary**; *Tracking active* stays on and no repair notice appears while you are known to still be at the last point.
- **New option *Still-there check*:** a person or device tracker from Home Assistant. While it reports a position near the last Dawarich point (place radius, at least 150 m, plus GPS accuracy), a long gap counts as standing still. If it reports a position far away, the tracking app really stopped and the alarm stays.
- Without the option, a Dawarich visit that is still open or ends with the last point counts as standing still for up to 24 hours.
- New attributes `stationary` and `stationary_source` (`entity` or `visit`) on *Tracking active*.
- **Trips.** While you are farther than the new option *Trip distance* (default 100 km) from home, *On trip* is on – with destination, country and flag, start, days, distance from home, farthest point, countries and cities. The integration finds the start by walking back through your points. Finished trips (3 hours or longer) are stored and shown in the new calendar *Trips*; events `trip_started` / `trip_ended` on the *Country, city & trip* entity and the event bus.
- **Upload delay** sensor: how late the newest point reached Dawarich – tells a tracking app that batches its uploads apart from one that stopped.
- **CO₂ this year** sensor and a CO₂ part in the year card's *travel* section – an estimate from Dawarich's time per travel mode (average speeds, emission factors of the German Environment Agency).
- **Long-term statistics.** Once a day the distance per day of every year is imported as the external statistic *Dawarich distance* – for the statistics graph and statistic cards, over all years. New option, on by default.
- **Confirm visits in zones** (option, off by default): suggested visits inside a Home Assistant zone are confirmed and named after the zone.
- **Map card** `custom:dawarich-map-card` (bundled, registered automatically): the routes of a day, coloured by travel mode, and the visits on Home Assistant's own map; page back day by day.
- **Assist sentences** in English and German (`custom_sentences/`) with intents for where you are, distance today / yesterday / this week / month / year, where you were on a day, and the trip in progress – work with the local agent, no AI needed.

### 🧰 Maintenance
- Setup tests with a fake Dawarich server (stationary, trips, zone confirmation, statistics, Assist sentences and answers) run in CI.

## 2026.12.5 – 2026-12-10

### 🐛 Fixed
- `get_year` for a year without a Dawarich digest switched the digest off for the current year until restart (empty travel modes, first visits and top places).

## 2026.12.4 – 2026-12-10

### ✨ Added
- **Year in review card** `custom:dawarich-year-card` (bundled, registered automatically): year picker for every year with data, stamps, months, daily heatmap, passport with flags and first visits, travel modes, time of day, top places, records and on this day. Follows the theme, `sections` option for smaller cards.
- Action `get_year`: everything about one year in one response, cached (1 h this year, 24 h past years).
- Sensor *On this day*: where you were on today's date in earlier years (refreshed once a day).
- Attributes `years` (km, countries, cities per year) and `records` (best year, most countries, most cities, busiest month) on *Total distance*.

### 🔧 Changed
- Large attributes (years, records, monthly values, digest, visit lists) are no longer written to the recorder.

### 🧰 Maintenance
- Release workflow also stamps the version into the bundled cards.

## 2026.12.3 – 2026-12-10

### ✨ Added
- Country names in Home Assistant's language: *Current country*, *Top country this year* and the country events translate whatever Dawarich stored ("Germany" / "Deutschland") via the ISO code; days per country are merged per country. Attributes `country_code` and `flag`.
- Action `get_daily_distance`: distance per day and month of a year (from Dawarich insights), e.g. for a year heatmap.
- Blueprint *Confirm suggested visits*: each suggestion as a notification with *Confirm* / *Decline*.

### 🔧 Changed
- The 24-hour points request no longer sends the undocumented `slim` parameter – only documented API parameters are used.

### 🧰 Maintenance
- Weekly workflow that checks the used endpoints against the API description of the newest Dawarich release and opens an issue on differences.

## 2026.12.2 – 2026-12-10

### 🔧 Changed
- *Tracking quality* ignores gaps while you stayed at a detected visit (a phone that does not move sends few points on purpose) and no longer rates days with few points as patchy.
- Country changes are compared by ISO code – mixed languages in Dawarich ("Germany" / "Deutschland") no longer cause false *country_changed* events. The event carries `country_code`.
- Blueprint *New country* uses the event entity and can notify only for countries not visited this year.

### 📖 Documentation
- README in English and German reorganised with contents, entity table, update schedule, troubleshooting and limitations.

### 🐛 Fixed
- Diagnostics redact the entry title (contains the e-mail), `lonlat`, addresses and place names.
- *Top country this year* and *first_this_year* also read the ISO code Dawarich 1.22 delivers (`iso_a2`).

## 2026.12.1 – 2026-12-10

### 🐛 Fixed
- Current country and city now also come from Dawarich's reverse geocoding (`country_name`, `geodata`) – was empty on Dawarich 1.22.
- Track distance and duration are always read as metres and seconds (short trips were shown wrong).
- Visit names prefer Dawarich's display name; generic places (*Unknown*, *Searched Address*) are ignored for *Current place*.
- Battery of trackers moved to the `battery` attribute (the `battery_level` property is deprecated in Home Assistant).
- `get_tracks` returns `distance_km`. *Travel days* renamed to *Days with movement* (it counts days with any movement).

## 2026.12.0 – 2026-12-10

### 🎉 First release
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
