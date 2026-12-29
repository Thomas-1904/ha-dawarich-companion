"""Setup tests with a fake Dawarich server: entities, stationary, trips, zones, statistics, Assist."""

from __future__ import annotations

from datetime import timedelta
import hashlib
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
import yaml
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.const import CONF_API_KEY, CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, intent
from homeassistant.util import dt as dt_util

from custom_components.dawarich_companion.const import (
    CONF_AUTO_CONFIRM_ZONES,
    CONF_PRESENCE_ENTITY,
    DOMAIN,
)

HOME = (51.09, 6.88)
EGYPT = (26.99756, 33.89915)
ROOT = Path(__file__).parents[1]


def _point(when, lat, lon, city, cc) -> dict[str, Any]:
    return {
        "timestamp": int(when.timestamp()),
        "latitude": str(lat),
        "longitude": str(lon),
        "city": city,
        "country_name": "Egypt" if cc == "EG" else "Germany",
        "geodata": {"properties": {"countrycode": cc}},
    }


class FakeClient:
    """Answers like Dawarich 1.22 for the endpoints the coordinator uses."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        now = dt_util.utcnow()
        self.server_version = "1.22.0"
        self.now = now
        self.newest = _point(now - timedelta(hours=7), *EGYPT, "Makadi Bay", "EG")
        self.updates: list[tuple[int, dict[str, Any]]] = []
        self.flights_features: list[dict[str, Any]] = []
        self.history = [
            self.newest,
            _point(now - timedelta(days=2), 27.25, 33.81, "Hurghada", "EG"),
            _point(now - timedelta(days=4), 50.05, 8.57, "Frankfurt", "DE"),
            _point(now - timedelta(days=4, hours=3), HOME[0] + 0.01, HOME[1], "Monheim", "DE"),
        ]

    async def stats(self):
        return {"totalDistanceKm": 9000, "yearlyStats": [
            {"year": self.now.year, "totalDistanceKm": 4200, "totalCountriesVisited": 2, "totalCitiesVisited": 5},
            {"year": self.now.year - 1, "totalDistanceKm": 3000},
        ]}

    async def latest_point(self, since, until):
        return self.newest

    async def visits(self, start, end):
        return [{
            "id": 7, "status": "suggested", "started_at": (self.now - timedelta(days=1)).isoformat(),
            "ended_at": (self.now - timedelta(days=1, hours=-2)).isoformat(), "name": "Unknown",
            "place": {"id": 3, "name": "Unknown", "latitude": 51.2, "longitude": 6.9},
        }]

    async def update_visit(self, visit_id, **fields):
        self.updates.append((visit_id, fields))
        return {}

    async def family_locations(self):
        return []

    async def tracks(self, start, end, per_page=None):
        return {"type": "FeatureCollection", "features": []}

    async def flights(self, start, end):
        return {"type": "FeatureCollection", "features": self.flights_features}

    async def points_window(self, start, end, per_page=2000, page=1, slim=False):
        return self.history if page == 1 else []

    async def all_points(self, start, end):
        return self.history

    async def residency(self, year):
        return {"countries": [{"country_name": "Germany", "iso_a2": "DE", "days": 300}]}

    async def insights(self, year):
        return {"year": year, "activityHeatmap": {"dailyData": {f"{year}-01-01": 5000, f"{year}-01-02": 2500}}}

    async def digest(self, year):
        return {"travelPatterns": {"activityBreakdown": {"driving": {"duration": 3600}, "walking": {"duration": 7200}}}}

    async def places(self, filter_="all"):
        return []

    async def photos(self, start, end):
        return []


@pytest.fixture
def fake():
    client = FakeClient()
    with patch("custom_components.dawarich_companion.DawarichClient", return_value=client):
        yield client


async def _setup(hass: HomeAssistant, options: dict[str, Any]) -> MockConfigEntry:
    hass.config.latitude, hass.config.longitude = HOME
    hass.states.async_set("zone.work", "0", {"latitude": 51.2, "longitude": 6.9, "radius": 300, "friendly_name": "Work"})
    hass.states.async_set("device_tracker.phone", "not_home", {"latitude": EGYPT[0] + 0.0003, "longitude": EGYPT[1], "gps_accuracy": 10})
    entry = MockConfigEntry(
        domain=DOMAIN, title="Dawarich (test)", data={CONF_URL: "https://d.example", CONF_API_KEY: "k"}, options=options
    )
    entry.add_to_hass(hass)
    hass.config.components.add("recorder")
    with patch("homeassistant.components.recorder.statistics.async_add_external_statistics") as stats:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
    entry.stats_mock = stats  # type: ignore[attr-defined]
    return entry


def _state(hass: HomeAssistant, entry: MockConfigEntry, domain: str, key: str):
    entity_id = er.async_get(hass).async_get_entity_id(domain, DOMAIN, f"{entry.entry_id}_{key}")
    assert entity_id, f"{domain} {key} missing"
    return hass.states.get(entity_id)


async def test_setup_stationary_trip_zones_statistics(hass: HomeAssistant, fake: FakeClient) -> None:
    entry = await _setup(hass, {CONF_PRESENCE_ENTITY: "device_tracker.phone", CONF_AUTO_CONFIRM_ZONES: True})

    # 7 h without a point, but the phone is still at the last point: standing still, not "off".
    assert _state(hass, entry, "binary_sensor", "tracking_active").state == "on"
    assert _state(hass, entry, "binary_sensor", "tracking_active").attributes["stationary_source"] == "entity"
    assert _state(hass, entry, "sensor", "tracking_quality").state == "stationary"

    trip = _state(hass, entry, "binary_sensor", "on_trip")
    assert trip.state == "on"
    assert trip.attributes["destination"] == "Makadi Bay" and trip.attributes["country_code"] == "EG"
    assert trip.attributes["start_known"] is True and trip.attributes["days"] >= 4
    assert [c["code"] for c in trip.attributes["countries"]] == ["DE", "EG"]
    # (calendar/image platforms need the web server, which these tests do not start)
    from custom_components.dawarich_companion.calendar import _trip_event  # noqa: PLC0415

    event = _trip_event(entry.runtime_data.data.trip, dt_util.utcnow())
    assert event.summary == "🇪🇬 Makadi Bay" and "Egypt" in event.description
    assert event.start <= dt_util.now() < event.end  # running trip: the calendar is on

    # Suggested visit inside zone.work: confirmed and named after the zone.
    assert fake.updates == [(7, {"status": "confirmed", "name": "Work"})]

    assert float(_state(hass, entry, "sensor", "co2_this_year").state) == 7.5
    assert _state(hass, entry, "sensor", "upload_delay").state == "unknown"

    # Distance of every year as external statistics, cumulative sum.
    entry.stats_mock.assert_called_once()
    _, metadata, rows = entry.stats_mock.call_args.args
    assert metadata["statistic_id"].startswith(f"{DOMAIN}:distance_") and metadata["unit_of_measurement"] == "km"
    assert len(rows) == 4 and rows[-1]["sum"] == 15.0

    # A new point shows up 20 minutes after it was recorded: upload delay.
    coordinator = entry.runtime_data
    fake.newest = fake.history[0] = _point(dt_util.utcnow() - timedelta(minutes=20), *EGYPT, "Makadi Bay", "EG")
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert 19 <= float(_state(hass, entry, "sensor", "upload_delay").state) <= 21

    # The upload delay survives a reload (stored on unload, restored on setup).
    hass.config.components.remove("recorder")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    assert 19 <= float(_state(hass, entry, "sensor", "upload_delay").state) <= 21

    # Back home: the trip ends, is stored and fires trip_ended.
    fake.newest = _point(dt_util.utcnow(), HOME[0], HOME[1], "Monheim", "DE")
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, entry, "binary_sensor", "on_trip").state == "off"
    assert _state(hass, entry, "event", "region").attributes["event_type"] == "trip_ended"
    assert coordinator.data.trips and coordinator.data.trips[-1]["destination"] == "Makadi Bay"


async def test_tracking_off_when_phone_moved_on(hass: HomeAssistant, fake: FakeClient) -> None:
    entry = await _setup(hass, {CONF_PRESENCE_ENTITY: "device_tracker.phone"})
    hass.states.async_set("device_tracker.phone", "not_home", {"latitude": 30.0, "longitude": 31.0})
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, entry, "binary_sensor", "tracking_active").state == "off"
    assert _state(hass, entry, "sensor", "tracking_quality").state == "off"
    assert fake.updates == []  # auto confirm is off by default


async def test_intents_and_sentences(hass: HomeAssistant, fake: FakeClient) -> None:
    from hassil import Intents, recognize  # noqa: PLC0415

    from custom_components.dawarich_companion.intent import async_setup_intents  # noqa: PLC0415

    await _setup(hass, {CONF_PRESENCE_ENTITY: "device_tracker.phone"})
    await async_setup_intents(hass)

    samples = {
        "de": {"wo bin ich gerade": "DawarichWhereAmI", "wie viele kilometer bin ich diese woche gefahren": "DawarichDistance",
               "wo war ich gestern": "DawarichWhereWas", "wo war ich am samstag": "DawarichWhereWas",
               "wie lange bin ich schon unterwegs": "DawarichTrip", "wie weit bin ich heute gefahren": "DawarichDistance"},
        "en": {"where am I": "DawarichWhereAmI", "how far did I drive this year": "DawarichDistance",
               "where was I on monday": "DawarichWhereWas", "how long have I been away": "DawarichTrip"},
    }
    for lang, cases in samples.items():
        intents = Intents.from_dict(yaml.safe_load((ROOT / "custom_components" / DOMAIN / "sentences" / lang / "dawarich_companion.yaml").read_text()))
        for text, expected in cases.items():
            result = recognize(text, intents)
            assert result is not None and result.intent.name == expected, (lang, text)

    hass.config.language = "de"
    resp = await intent.async_handle(hass, "test", "DawarichWhereAmI", {}, language="de")
    assert "Makadi Bay" in resp.speech["plain"]["speech"] and "Tagen unterwegs" in resp.speech["plain"]["speech"]
    resp = await intent.async_handle(hass, "test", "DawarichDistance", {"period": {"value": "year"}}, language="de")
    assert "4.200 Kilometer" in resp.speech["plain"]["speech"]
    resp = await intent.async_handle(hass, "test", "DawarichTrip", {}, language="en")
    assert "kilometres from home" in resp.speech["plain"]["speech"] and "Egypt" in resp.speech["plain"]["speech"]
    resp = await intent.async_handle(hass, "test", "DawarichWhereWas", {"day": {"value": "yesterday"}}, language="de")
    assert resp.speech["plain"]["speech"].startswith("Gestern warst du bei") or "keine Besuche" in resp.speech["plain"]["speech"]


async def test_install_sentences(hass: HomeAssistant, fake: FakeClient, tmp_path) -> None:
    hass.config.config_dir = str(tmp_path)
    from custom_components.dawarich_companion.sentences import LANGUAGES, SOURCE, async_install_sentences  # noqa: PLC0415

    # LANGUAGES is a fixed list (no file access in the event loop) and must match the shipped folders
    assert sorted(LANGUAGES) == sorted(p.name for p in SOURCE.iterdir() if p.is_dir())
    hass.config.language = "de"
    written = await async_install_sentences(hass)
    assert len(written) == 1 and written[0].endswith("custom_sentences/de/dawarich_companion.yaml")
    assert Path(written[0]).read_text(encoding="utf-8").startswith("# Companion for Dawarich")
    both = await async_install_sentences(hass, ["de", "en"])
    assert len(both) == 2 and all(Path(p).is_file() for p in both)


async def test_refresh_installed_sentences(hass: HomeAssistant, fake: FakeClient, tmp_path) -> None:
    hass.config.config_dir = str(tmp_path)
    from custom_components.dawarich_companion.sentences import (  # noqa: PLC0415
        EARLIER_HASHES,
        async_forget_sentences,
        async_install_sentences,
        async_refresh_installed_sentences,
    )

    assert await async_refresh_installed_sentences(hass) == []  # nothing installed: nothing created
    assert not Path(hass.config.path("custom_sentences", "de", "dawarich_companion.yaml")).exists()
    [path] = await async_install_sentences(hass, ["de"])
    assert await async_refresh_installed_sentences(hass) == []  # already current

    # edited by the user: stays, also when a later version ships other sentences
    file = Path(path)
    shipped = file.read_bytes()
    edited = shipped + b"# my own sentence\n"
    file.write_bytes(edited)
    assert await async_refresh_installed_sentences(hass) == []
    new_source = tmp_path / "shipped"
    for lang in ("de", "en"):
        (new_source / lang).mkdir(parents=True)
        (new_source / lang / file.name).write_bytes(b"# next version\n")
    with patch("custom_components.dawarich_companion.sentences.SOURCE", new_source):
        assert await async_refresh_installed_sentences(hass) == []
        assert file.read_bytes() == edited
        # unchanged since the installation: updated
        file.write_bytes(shipped)
        assert await async_refresh_installed_sentences(hass) == [path]
        assert file.read_bytes() == b"# next version\n"

        # installed by 2026.12.13 or older, without a stored hash
        await async_forget_sentences(hass)
        file.write_bytes(shipped)
        with patch.dict(EARLIER_HASHES, {"de": hashlib.sha256(shipped).hexdigest()}):
            assert await async_refresh_installed_sentences(hass) == [path]
        await async_forget_sentences(hass)
        file.write_bytes(edited)
        assert await async_refresh_installed_sentences(hass) == []
        assert file.read_bytes() == edited


async def test_diagnostics_redacted(hass: HomeAssistant, fake: FakeClient) -> None:
    import json  # noqa: PLC0415

    from custom_components.dawarich_companion.api import DawarichConnectionError  # noqa: PLC0415
    from custom_components.dawarich_companion.diagnostics import async_get_config_entry_diagnostics  # noqa: PLC0415

    async def family_locations():
        return {"locations": [{"user_id": 987654, "email": "secret@example.org", "email_initial": "SECRET"}]}

    async def points_window(start, end, per_page=2000, page=1, slim=False):
        return [{"timestamp": 1, "tracker_id": "secret-phone", "geodata": {"properties": {"extent": [6.123456, 51.1]}}}]

    async def tracks(start, end, per_page=None):
        return {"features": [{"properties": {"original_geometry": "secretline"}}]}

    async def areas():
        raise DawarichConnectionError("/api/v1/areas: Cannot connect to host secret.example.org:443")

    entry = await _setup(hass, {})
    fake.family_locations, fake.points_window, fake.tracks, fake.areas = family_locations, points_window, tracks, areas
    text = json.dumps(await async_get_config_entry_diagnostics(hass, entry), default=str)
    assert "987654" not in text and "6.123456" not in text and "secret" not in text.lower()
    assert "connection failed" in text


async def test_forwarding(hass: HomeAssistant, fake: FakeClient) -> None:
    from homeassistant.helpers import issue_registry as ir  # noqa: PLC0415

    from custom_components.dawarich_companion.const import CONF_FORWARD_ENTITIES  # noqa: PLC0415

    sent: list[dict] = []

    async def send_points(features):
        sent.extend(features)

    fake.send_points = send_points
    hass.states.async_set("device_tracker.car", "not_home", {"latitude": 50.0, "longitude": 8.0})
    entry = await _setup(hass, {CONF_FORWARD_ENTITIES: ["device_tracker.car"]})
    sensor = lambda: _state(hass, entry, "sensor", "forwarding")  # noqa: E731
    assert sensor().state == "waiting"

    last_seen = dt_util.utcnow() - timedelta(minutes=10)
    hass.states.async_set(
        "device_tracker.car", "not_home",
        {"latitude": 50.1, "longitude": 8.1, "battery": 77, "velocity": 36, "last_seen": int(last_seen.timestamp())},
    )
    await hass.async_block_till_done()
    assert len(sent) == 1 and sensor().state == "ok"
    props = sent[0]["properties"]
    assert props["battery_level"] == 0.77 and props["speed"] == 10.0
    assert props["timestamp"].startswith(last_seen.replace(microsecond=0).isoformat()[:16])

    hass.states.async_set("device_tracker.car", "unavailable", {})
    await hass.async_block_till_done()
    issue_id = f"forward_unavailable_{entry.entry_id}_device_tracker.car"
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    assert sensor().state == "unavailable"

    hass.states.async_set("device_tracker.car", "home", {"source_type": "router"})
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
    assert sensor().state == "no_location" and len(sent) == 1


async def test_server_update(hass: HomeAssistant, fake: FakeClient) -> None:
    from custom_components.dawarich_companion.update import clean_version  # noqa: PLC0415

    release = {"version": "1.23.0", "url": "https://github.com/Freika/dawarich/releases/tag/1.23.0", "notes": "Notes"}
    with patch("custom_components.dawarich_companion.update.async_fetch_latest_release", return_value=release):
        entry = await _setup(hass, {})
        await hass.async_block_till_done()
    state = _state(hass, entry, "update", "server_update")
    assert state.state == "on"
    assert state.attributes["installed_version"] == "1.22.0"
    assert state.attributes["latest_version"] == "1.23.0"
    assert state.attributes["release_url"].endswith("1.23.0")
    assert not state.attributes["supported_features"] & 1  # display only, no install
    assert clean_version("v1.22.1") == "1.22.1" and clean_version("") is None


async def test_presence_unusable(hass: HomeAssistant, fake: FakeClient) -> None:
    from homeassistant.helpers import issue_registry as ir  # noqa: PLC0415

    entry = await _setup(hass, {CONF_PRESENCE_ENTITY: "device_tracker.phone"})
    coordinator = entry.runtime_data
    issue_id = f"presence_unusable_{entry.entry_id}"
    # A tracker that lost its coordinates (state unknown): no notice during the first hour ...
    hass.states.async_set("device_tracker.phone", "unknown", {"last_latitude": EGYPT[0]})
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
    # ... then a repair notice, and no stationary evidence from it.
    coordinator._presence_bad_since = dt_util.utcnow() - timedelta(hours=2)
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    assert _state(hass, entry, "binary_sensor", "tracking_active").attributes["stationary_source"] != "entity"
    # Coordinates are back: the notice disappears.
    hass.states.async_set("device_tracker.phone", "not_home", {"latitude": EGYPT[0], "longitude": EGYPT[1], "gps_accuracy": 10})
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


async def test_airtrail_flight_counts_as_trip(hass: HomeAssistant, fake: FakeClient) -> None:
    """A flight synced from AirTrail adds to today's distance and becomes the last trip."""
    entry = await _setup(hass, {})
    assert float(_state(hass, entry, "sensor", "distance_today").state) == 0

    dep = max(dt_util.utcnow() - timedelta(hours=2), dt_util.start_of_local_day() + timedelta(minutes=1))
    fake.flights_features = [{
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": [[33.80, 27.18], [6.77, 51.29]]},
        "properties": {
            "id": 1, "from_code": "HRG", "to_code": "DUS", "flight_number": "DE1453",
            "flight_date": dep.date().isoformat(), "departure_time": dep.isoformat(),
            "arrival_time": (dep + timedelta(hours=1)).isoformat(), "distance_km": 500,
        },
    }]
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()

    assert float(_state(hass, entry, "sensor", "distance_today").state) == 500
    last = _state(hass, entry, "sensor", "last_trip")
    assert float(last.state) == 500
    assert last.attributes["mode"] == "flying" and last.attributes["flight"]["to"] == "DUS"


async def test_arrived_home_after_the_last_point(hass: HomeAssistant, fake: FakeClient) -> None:
    """The app sleeps on arrival: the newest point is still on the way, the phone has been home ever since."""
    entry = await _setup(hass, {CONF_PRESENCE_ENTITY: "device_tracker.phone"})
    coordinator = entry.runtime_data
    now = dt_util.utcnow()
    fake.newest = _point(now - timedelta(hours=8), HOME[0] + 0.03, HOME[1], "Monheim", "DE")  # 3.3 km from home
    home = {"latitude": HOME[0], "longitude": HOME[1], "gps_accuracy": 10}
    hass.states.async_set("device_tracker.phone", "home", home)
    coordinator._settled = {
        "entity_id": "device_tracker.phone", "latitude": HOME[0], "longitude": HOME[1], "zone": "home",
        "since": now - timedelta(hours=7, minutes=45), "seen": now - timedelta(minutes=10),
    }
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, entry, "binary_sensor", "tracking_active").state == "on"
    assert _state(hass, entry, "sensor", "tracking_quality").state == "stationary"

    # Kept over a reload.
    hass.config.components.remove("recorder")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    assert _state(hass, entry, "binary_sensor", "tracking_active").state == "on"

    # The phone leaves without new points: tracking really stopped.
    hass.states.async_set("device_tracker.phone", "not_home", {**home, "latitude": HOME[0] - 0.05})
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, entry, "binary_sensor", "tracking_active").state == "off"

    # Coming home hours after the last point does not hide the outage either.
    hass.states.async_set("device_tracker.phone", "home", home)
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, entry, "binary_sensor", "tracking_active").state == "off"


async def test_stay_is_no_gap(hass: HomeAssistant, fake: FakeClient) -> None:
    """Hours at home without points, followed by new ones: covered by the presence entity."""
    entry = await _setup(hass, {CONF_PRESENCE_ENTITY: "device_tracker.phone"})
    coordinator = entry.runtime_data
    now = dt_util.utcnow()
    ago = lambda h: _point(now - timedelta(hours=h), *EGYPT, "Makadi Bay", "EG")  # noqa: E731
    fake.newest = ago(0.1)
    fake.history = [ago(h / 2) for h in range(0, 48) if not 4 < h < 22]
    coordinator._stays = []
    coordinator._settled = None
    coordinator._quality_at = None
    await coordinator.async_refresh()
    assert coordinator.data.quality["quality"] == "patchy"
    coordinator._stays = [(now - timedelta(hours=11), now - timedelta(hours=2))]
    await coordinator.async_refresh()
    assert coordinator.data.quality["quality"] == "good"


async def test_new_year_without_digest(hass: HomeAssistant, fake: FakeClient) -> None:
    """In January there is no digest yet; it must be picked up as soon as Dawarich has one."""
    from custom_components.dawarich_companion.api import DawarichNotSupported  # noqa: PLC0415

    good = fake.digest

    async def missing(year):
        raise DawarichNotSupported("digest")

    fake.digest = missing
    entry = await _setup(hass, {})
    assert _state(hass, entry, "sensor", "co2_this_year").state == "unknown"
    fake.digest = good
    entry.runtime_data._slow_at = None
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert float(_state(hass, entry, "sensor", "co2_this_year").state) == 7.5


async def test_plan_without_residency(hass: HomeAssistant, fake: FakeClient) -> None:
    """403 on one endpoint (Dawarich Cloud Lite) only switches that feature off."""
    from custom_components.dawarich_companion.api import DawarichForbidden  # noqa: PLC0415

    async def forbidden(year):
        raise DawarichForbidden("residency")

    good = fake.residency
    fake.residency = forbidden
    entry = await _setup(hass, {})
    assert not hass.config_entries.flow.async_progress()
    assert _state(hass, entry, "sensor", "top_country_year").state == "unavailable"
    assert float(_state(hass, entry, "sensor", "total_distance").state) == 9000

    # Asked again after a day, so an upgrade is noticed without a restart.
    fake.residency = good
    coordinator = entry.runtime_data
    coordinator._slow_at = None
    await coordinator.async_refresh()
    assert coordinator.data.residency is None
    coordinator._unsupported["residency"] -= timedelta(days=2)
    coordinator._slow_at = None
    await coordinator.async_refresh()
    assert coordinator.data.residency is not None and "residency" not in coordinator.data.unsupported


async def test_statistics_need_every_year(hass: HomeAssistant, fake: FakeClient) -> None:
    """The sums are cumulative: a year that failed to load must not be left out."""
    from custom_components.dawarich_companion.api import DawarichConnectionError  # noqa: PLC0415

    good = fake.insights

    async def flaky(year):
        if year != fake.now.year:
            raise DawarichConnectionError("insights")
        return await good(year)

    fake.insights = flaky
    entry = await _setup(hass, {})
    entry.stats_mock.assert_not_called()
    coordinator = entry.runtime_data
    assert coordinator._stats_day is None and coordinator._stats_retry_at is not None


async def test_cleanup(hass: HomeAssistant, fake: FakeClient) -> None:
    """Notices of a forwarded tracker disappear with the option and with the account."""
    from homeassistant.helpers import issue_registry as ir  # noqa: PLC0415

    from custom_components.dawarich_companion.const import CONF_FORWARD_ENTITIES  # noqa: PLC0415

    hass.states.async_set("device_tracker.car", "unavailable", {})
    entry = await _setup(hass, {CONF_FORWARD_ENTITIES: ["device_tracker.car"]})
    issue_id = f"forward_unavailable_{entry.entry_id}_device_tracker.car"
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    hass.config.components.remove("recorder")
    hass.config_entries.async_update_entry(entry, options={CONF_FORWARD_ENTITIES: []})
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert not [i for d, i in ir.async_get(hass).issues if d == DOMAIN]


async def test_calendar_shows_overnight_stay(hass: HomeAssistant, fake: FakeClient) -> None:
    """Dawarich filters visits by their start; a stay from the evening before belongs to the day as well."""
    from custom_components.dawarich_companion.calendar import VisitsCalendar  # noqa: PLC0415

    entry = await _setup(hass, {})
    day = dt_util.start_of_local_day()
    rows = [
        {"id": 1, "status": "confirmed", "name": "Old", "started_at": (day - timedelta(hours=9)).isoformat(),
         "ended_at": (day - timedelta(hours=8)).isoformat()},
        {"id": 2, "status": "confirmed", "name": None, "started_at": (day - timedelta(hours=3)).isoformat(),
         "ended_at": (day + timedelta(hours=7)).isoformat()},
    ]

    async def visits(start, end):
        return [r for r in rows if start <= dt_util.parse_datetime(r["started_at"]) <= end]

    fake.visits = visits
    events = await VisitsCalendar(entry.runtime_data).async_get_events(hass, day, day + timedelta(days=1))
    assert [e.uid for e in events] == ["2"] and events[0].summary == "Visit"
