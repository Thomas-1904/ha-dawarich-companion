"""Tests for the pure parsing helpers (run: python -m pytest tests)."""

from datetime import datetime, timezone
import importlib.util
from pathlib import Path

import sys
import types

# Load the pure modules without the package __init__ (which needs Home Assistant).
_pkg = types.ModuleType("dc")
_pkg.__path__ = [str(Path(__file__).parents[1] / "custom_components/dawarich_companion")]
sys.modules["dc"] = _pkg
parsing = importlib.import_module("dc.parsing")
countries = importlib.import_module("dc.countries")

STATS = {
    "totalDistanceKm": 337104,
    "totalPointsTracked": 340732,
    "totalReverseGeocodedPoints": 340729,
    "totalCountriesVisited": 20,
    "totalCitiesVisited": 207,
    "yearlyStats": [
        {
            "year": 2026,
            "totalDistanceKm": 18450,
            "totalCountriesVisited": 4,
            "totalCitiesVisited": 61,
            "monthlyDistanceKm": {"january": 900, "december": 3620},
        }
    ],
}


def test_year_and_month():
    assert parsing.year_stats(STATS, 2026)["totalDistanceKm"] == 18450
    assert parsing.year_stats(STATS, 2025) is None
    assert parsing.month_distance(STATS, 2026, 12) == 3620.0
    assert parsing.month_distance(STATS, 2026, 5) is None


def test_parse_time():
    assert parsing.parse_time(1765360000) == datetime.fromtimestamp(1765360000, tz=timezone.utc)
    assert parsing.parse_time(1765360000000) == datetime.fromtimestamp(1765360000, tz=timezone.utc)
    assert parsing.parse_time("2026-12-09T18:10:00Z").hour == 18
    assert parsing.parse_time("2026-12-09T19:10:00+01:00").hour == 18
    assert parsing.parse_time("nope") is None


def test_visits():
    raw = [
        {
            "id": 2,
            "name": "100 Montaditos, Calle del Príncipe, 18, Madrid",
            "status": "suggested",
            "started_at": "2026-12-09T18:10:00Z",
            "ended_at": "2026-12-09T19:30:00Z",
            "duration": 80,
            "place": {"id": 9, "name": "100 Montaditos", "latitude": "40.41", "longitude": "-3.70", "city": "Madrid", "country": "Spain"},
        },
        {"id": 1, "name": "Home", "status": "confirmed", "started_at": "2026-12-09T08:00:00Z", "ended_at": None, "place": {}},
        {"id": 3, "started_at": None},
    ]
    visits = parsing.normalize_visits(raw)
    assert [v["id"] for v in visits] == [1, 2]
    assert visits[1]["short_name"] == "100 Montaditos"
    assert visits[1]["latitude"] == 40.41 and visits[1]["city"] == "Madrid"
    assert visits[0]["duration_min"] is None
    assert parsing.normalize_visits({"visits": raw})[0]["id"] == 1
    assert parsing.visit_to_json(visits[1])["start"].startswith("2026-12-09T18:10")


def test_point_and_residency():
    p = parsing.normalize_point({"timestamp": 1765360000, "latitude": 27.0, "longitude": 33.9, "battery": 81.4, "accuracy": "12"})
    assert p["battery"] == 81 and p["accuracy"] == 12.0
    assert parsing.normalize_point(None) is None
    top, lst = parsing.residency_top(
        {"countries": [{"country_name": "Egypt", "country_code": "EG", "days": 8}, {"country_name": "Germany", "country_code": "DE", "days": 300}]}
    )
    assert top == "Germany" and lst[1]["days"] == 8


def test_family_photos_overland():
    fam = parsing.normalize_family(
        {"locations": [{"user_id": 7, "email": "kaya@example.org", "latitude": "51.1", "longitude": "6.9", "battery": 55, "timestamp": 1765360000},
                       {"user_id": 8, "email": "x@example.org"}]}
    )
    assert len(fam) == 1 and fam[0]["user_id"] == "7" and fam[0]["battery"] == 55
    photos = parsing.normalize_photos([
        {"id": 1, "source": "immich", "localDateTime": "2026-12-09T10:00:00Z", "city": "Hurghada"},
        {"id": 2, "source": "immich", "localDateTime": "2026-12-10T09:00:00Z"},
    ])
    assert photos[0]["id"] == "2"
    f = parsing.overland_feature(51.1, 6.9, datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc), "person.me", accuracy=12, battery=80)
    assert f["geometry"]["coordinates"] == [6.9, 51.1]
    assert f["properties"]["battery_level"] == 0.8 and f["properties"]["device_id"] == "person.me"


def test_blueprints_load():
    import yaml

    class Loader(yaml.SafeLoader):
        pass

    Loader.add_constructor("!input", lambda loader, node: ("input", loader.construct_scalar(node)))
    for path in (Path(__file__).parents[1] / "blueprints").rglob("*.yaml"):
        data = yaml.load(path.read_text(), Loader=Loader)
        assert data["blueprint"]["domain"] == "automation"


def test_translations_cover_entities():
    import json

    base = Path(__file__).parents[1] / "custom_components/dawarich_companion"
    en = json.loads((base / "translations/en.json").read_text())
    de = json.loads((base / "translations/de.json").read_text())
    for platform, keys in en["entity"].items():
        assert set(keys) == set(de["entity"][platform]), platform
    assert set(en["services"]) == set(de["services"])


def _t(h, m=0):
    return datetime(2026, 12, 10, h, m, tzinfo=timezone.utc)


def test_tracking_quality():
    now = _t(12)
    dense = [now - parsing.timedelta(minutes=15 * i) for i in range(96)]
    assert parsing.tracking_quality(dense, now, 6)["quality"] == "good"
    gap = [t for t in dense if not (_t(2) <= t <= _t(8))]
    q = parsing.tracking_quality(gap, now, 6)
    assert q["quality"] == "patchy" and q["largest_gap_min"] >= 360
    assert parsing.tracking_quality([_t(1)], now, 6)["quality"] == "off"
    assert parsing.tracking_quality([], now, 6) == {"points": 0, "largest_gap_min": 1440, "quality": "off"}


def test_tracks_and_km():
    raw = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"id": 2, "start_at": "2026-12-10T08:00:00Z", "end_at": "2026-12-10T08:30:00Z",
                                           "distance": 12500, "duration": 1800, "dominant_mode": "driving"}},
        {"type": "Feature", "properties": {"id": 1, "start_at": "2026-12-10T07:00:00Z", "distance": 250, "duration": 600}},
    ]}
    tracks = parsing.normalize_tracks(raw)
    assert [t["id"] for t in tracks] == [1, 2]
    assert tracks[1]["km"] == 12.5 and tracks[1]["duration_min"] == 30 and tracks[0]["km"] == 0.25 and tracks[0]["duration_min"] == 10


def test_current_place():
    point = {"timestamp": _t(12), "latitude": 51.0, "longitude": 6.9}
    places = parsing.normalize_places([{"id": 7, "name": "Büro, Köln", "latitude": 51.0004, "longitude": 6.9}])
    p = parsing.current_place([], point, places, 100)
    assert p["name"] == "Büro" and p["source"] == "place" and 40 <= p["distance_m"] <= 50
    assert parsing.current_place([], point, places, 20) is None
    visit = parsing.normalize_visit({"id": 1, "name": "Zuhause, Monheim", "status": "confirmed",
                                     "started_at": "2026-12-10T09:00:00Z", "ended_at": "2026-12-10T11:55:00Z"})
    v = parsing.current_place([visit], point, places, 100)
    assert v["source"] == "visit" and v["name"] == "Zuhause"


def test_thin_positions():
    rows = [(_t(10, i), 51.0 + i * 0.00001, 6.9) for i in range(10)]  # ~1 m apart, 1 min apart
    assert parsing.thin_positions(rows, 30) == [0]
    rows.append((_t(10, 30), 51.0, 6.9))
    assert parsing.thin_positions(rows, 30) == [0, 10]
    rows.append((_t(10, 31), 51.01, 6.9))
    assert parsing.thin_positions(rows, 30)[-1] == 11


def test_point_country_from_geodata():
    p = parsing.normalize_point({"timestamp": 1796889422, "city": None, "country": None, "country_name": "Ägypten",
                                 "geodata": {"properties": {"country": "Ägypten", "countrycode": "EG", "district": "Makadi Bay"}}})
    assert p["country"] == "Ägypten" and p["city"] == "Makadi Bay" and p["country_code"] == "EG"
    q = parsing.normalize_point({"timestamp": 1796889422, "country_name": "Deutschland"})
    assert q["country_code"] == "DE"


def test_generic_places_ignored():
    point = {"timestamp": _t(12), "latitude": 51.0, "longitude": 6.9}
    places = parsing.normalize_places([{"id": 1, "name": "Unknown", "latitude": 51.0, "longitude": 6.9}])
    assert parsing.current_place([], point, places, 100) is None


def test_visit_display_name():
    v = parsing.normalize_visit({"id": 1, "name": "Searched Address", "display_name": "Strand", "status": "confirmed",
                                 "started_at": "2026-12-10T09:00:00Z"})
    assert v["name"] == "Strand"


def test_tracking_quality_ignores_stays():
    now = _t(12)
    night = [_t(1) - parsing.timedelta(hours=h) for h in range(13)]
    times = night + [_t(9), _t(10), _t(11), _t(11, 50)]
    assert parsing.tracking_quality(times, now, 6)["quality"] == "patchy"
    q = parsing.tracking_quality(times, now, 6, covered=[(_t(1), _t(9))])
    assert q["quality"] == "good" and q["largest_gap_min"] < 240


def test_residency_code_from_iso():
    top, rows = parsing.residency_top(
        {"countries": [{"country_name": "Germany", "iso_a2": "DE", "days": 3}, {"country_name": "Deutschland", "days": 30},
                       {"country_name": "Ägypten", "days": 8}]},
        "de",
    )
    assert top == "Deutschland" and rows[0] == {"country": "Deutschland", "code": "DE", "flag": "🇩🇪", "days": 33}
    assert rows[1]["code"] == "EG"


def test_countries():
    assert countries.country_code("Deutschland") == countries.country_code("germany") == "DE"
    assert countries.country_code("Tschechien") == "CZ" and countries.country_code("Czech Republic") == "CZ"
    assert countries.country_name("EG", "de") == "Ägypten" and countries.country_name("EG", "fr-CA") == "Égypte"
    assert countries.country_name("XX", "de", "fallback") == "fallback"


def test_daily_distance():
    ins = {"year": 2026, "activityHeatmap": {"dailyData": {"2026-12-03": 3577700, "2026-12-04": 0, "2026-12-11": 0, "2026-11-30": 7181},
                                              "currentStreak": 3, "longestStreak": 305}}
    r = parsing.daily_distance(ins, "2026-12-10")
    assert r["days"] == {"2026-11-30": 7.2, "2026-12-03": 3577.7, "2026-12-04": 0.0}
    assert r["months"] == {"2026-11": 7.2, "2026-12": 3577.7} and r["active_days"] == 2 and r["longest_streak"] == 305


def test_years_and_records():
    ys = parsing.years_summary(STATS)
    assert ys[0]["year"] == 2026 and ys[0]["km"] == 18450
    rec = parsing.all_time_records(STATS)
    assert rec["most_km"]["year"] == 2026 and rec["busiest_month"] == {"year": 2026, "month": 12, "km": 3620}


def test_year_review_and_on_this_day():
    ins = {"activityHeatmap": {"dailyData": {"2026-12-03": 3577700, "2026-12-04": 1000}, "longestStreak": 5}}
    res = {"countries": [{"country_name": "Germany", "iso_a2": "DE", "days": 2}, {"country_name": "Deutschland", "days": 3}]}
    dg = {"firstTimeVisits": {"countries": ["Czechia"], "cities": ["Prag"]},
          "travelPatterns": {"activityBreakdown": {"driving": {"duration": 3600}, "stationary": {"duration": 99}}}}
    r = parsing.year_review(2026, STATS, dg, res, ins, "de", "2026-12-10")
    assert r["km"] == 18450 and r["country_days"][0]["days"] == 5 and r["country_days"][0]["country"] == "Deutschland"
    assert r["first_time"]["countries"][0]["country"] == "Tschechien" and r["travel_modes"] == {"driving": 3600}
    assert r["records"]["farthest_day"] == {"date": "2026-12-03", "km": 3577.7} and r["records"]["busiest_month"]["month"] == 12
    v = parsing.normalize_visits([{"id": 1, "name": "Strand, Hurghada", "status": "confirmed", "started_at": "2025-12-10T09:00:00Z", "duration": 120},
                                  {"id": 2, "name": "Unknown", "status": "confirmed", "started_at": "2025-12-10T12:00:00Z", "duration": 300}])
    otd = parsing.on_this_day({2025: v, 2024: []})
    assert otd == [{"year": 2025, "place": "Strand", "places": ["Strand"], "city": None}]


def test_stationary_check():
    now = _t(12)
    point = {"timestamp": _t(4), "latitude": 26.9975, "longitude": 33.8991}
    near = {"latitude": 26.99753, "longitude": 33.89915, "accuracy": 15, "updated": _t(11, 50)}
    assert parsing.stationary_check(point, now, 6, 150, near) == {"source": "entity", "distance_m": 6}
    far = dict(near, latitude=27.05)
    assert parsing.stationary_check(point, now, 6, 150, far) is None
    old = dict(near, updated=_t(1))
    assert parsing.stationary_check(point, now, 6, 150, old) is None
    visit = {"status": "suggested", "start": _t(3), "end": None}
    assert parsing.stationary_check(point, now, 6, 150, old, [visit])["source"] == "visit"
    # a fresh position far away overrules the open visit: the app stopped while moving
    assert parsing.stationary_check(point, now, 6, 150, far, [visit]) is None
    assert parsing.stationary_check(point, now, 6, 150, None, [dict(visit, end=_t(4))])["source"] == "visit"
    assert parsing.stationary_check(point, now, 6, 150, None, [dict(visit, end=_t(3, 30))]) is None
    assert parsing.stationary_check(point, now, 6, 150, None, [dict(visit, status="declined")]) is None
    assert parsing.stationary_check(None, now, 6, 150, near) is None
    days_later = _t(12) + parsing.timedelta(days=2)
    assert parsing.stationary_check(point, days_later, 6, 150, None, [visit]) is None


def test_tracking_quality_stationary():
    now = _t(12)
    assert parsing.tracking_quality([_t(1)], now, 6, stationary=True)["quality"] == "stationary"
    dense = [now - parsing.timedelta(minutes=15 * i) for i in range(96)]
    assert parsing.tracking_quality(dense, now, 6, stationary=True)["quality"] == "good"


def test_trip_summary():
    home = (51.09, 6.88)
    pts = [
        {"timestamp": _t(1), "latitude": 50.0, "longitude": 8.0, "city": "Frankfurt", "country_code": "DE"},
        {"timestamp": _t(5), "latitude": 26.9975, "longitude": 33.8991, "city": "Makadi Bay", "country_code": "EG"},
        {"timestamp": _t(9), "latitude": 27.25, "longitude": 33.81, "city": "Hurghada", "country_code": "EG"},
    ]
    t = parsing.trip_summary(pts, home, _t(0), _t(12), "de")
    assert t["destination"] == "Makadi Bay" and t["country"] == "Ägypten" and t["flag"] == "🇪🇬"
    assert [c["code"] for c in t["countries"]] == ["DE", "EG"] and t["cities"] == ["Frankfurt", "Makadi Bay", "Hurghada"]
    assert t["days"] == 1 and t["farthest_km"] > 3000 and 2900 < t["km_from_home"] < t["farthest_km"]
    j = parsing.trip_to_json(t)
    assert isinstance(j["start"], str) and parsing.trip_from_json(j)["start"] == _t(0)
    desc = list(reversed([{"timestamp": _t(0), "latitude": 51.09, "longitude": 6.9}] + pts))
    assert parsing.trip_start(desc, home, 100) == (_t(1), True)
    assert parsing.trip_start(desc[:2], home, 100) == (_t(5), False)
    assert parsing.trip_start([], home, 100) == (None, False)


def test_co2_estimate():
    est = parsing.co2_estimate({"driving": 3600, "walking": 7200, "flying": {"duration": 3600}, "unknown": 99})
    assert est["by_mode"]["driving"] == {"km": 45, "kg": 7.5}
    assert est["by_mode"]["walking"]["kg"] == 0 and "unknown" not in est["by_mode"]
    assert est["total_kg"] == round(7.47 + 128.4, 1)
    assert parsing.co2_estimate({}) is None and parsing.co2_estimate({"stationary": 500}) is None
    # real flights from AirTrail replace the time-based guess for flying
    flights = [{"km": 3000.0}, {"km": 2000.0}, {"km": None}]
    est = parsing.co2_estimate({"driving": 3600, "flying": 3600}, flights)
    assert est["by_mode"]["flying"] == {"km": 5000, "kg": 1070.0, "flights": 2}
    assert est["total_kg"] == round(7.47 + 1070.0, 1)
    assert parsing.co2_estimate(None, flights)["by_mode"]["flying"]["km"] == 5000
    assert parsing.co2_estimate({"walking": 60}, [])["by_mode"].keys() == {"walking"}


def test_zone_for_and_statistics():
    zones = [{"name": "Home", "latitude": 51.0, "longitude": 7.0, "radius": 100},
             {"name": "Town", "latitude": 51.0, "longitude": 7.0, "radius": 5000}]
    assert parsing.zone_for(51.0003, 7.0, zones)["name"] == "Home"
    assert parsing.zone_for(51.01, 7.0, zones)["name"] == "Town"
    assert parsing.zone_for(52.0, 7.0, zones) is None and parsing.zone_for(None, 7.0, zones) is None
    rows = parsing.distance_statistics({"2026-01-02": 3.5, "2026-01-01": 10, "bad": 1}, parsing.timezone(parsing.timedelta(hours=1)))
    assert [r["sum"] for r in rows] == [10, 13.5] and rows[0]["start"].isoformat() == "2025-12-31T23:00:00+00:00"
    india = parsing.distance_statistics({"2026-01-01": 1}, parsing.timezone(parsing.timedelta(hours=5, minutes=30)))
    assert india[0]["start"].minute == 0


def test_forward_point():
    now = _t(12)
    base = {"latitude": 51.0, "longitude": 7.0}
    p = parsing.forward_point({**base, "battery": 80, "velocity": 36, "gps_accuracy": 8, "vertical_accuracy": 4}, _t(11), now)
    assert p["when"] == _t(11) and p["battery"] == 80 and p["speed"] == 10.0 and p["accuracy"] == 8 and p["vertical_accuracy"] == 4
    assert parsing.forward_point({**base, "last_seen": int(_t(10).timestamp())}, _t(11), now)["when"] == _t(10)
    assert parsing.forward_point({**base, "last_timestamp": int(_t(9).timestamp() * 1000)}, _t(11), now)["when"] == _t(9)
    assert parsing.forward_point({**base, "timestamp": _t(8).isoformat()}, _t(11), now)["when"] == _t(8)
    old = now - parsing.timedelta(days=30)
    assert parsing.forward_point({**base, "last_seen": old.isoformat()}, _t(11), now)["when"] == _t(11)
    ahead = now + parsing.timedelta(hours=2)
    assert parsing.forward_point({**base, "last_seen": ahead.isoformat()}, _t(11), now)["when"] == _t(11)
    assert parsing.forward_point({**base, "battery_level": 55, "speed": 1}, _t(11), now)["battery"] == 55
    # "speed" (m/s) wins over "velocity" (km/h, OwnTracks)
    assert parsing.forward_point({**base, "speed": 2, "velocity": 36}, _t(11), now)["speed"] == 2
    assert parsing.forward_point({"source_type": "router"}, _t(11), now) is None
    f = parsing.overland_feature(51.0, 7.0, _t(1), "x", vertical_accuracy=3)
    assert f["properties"]["vertical_accuracy"] == 3


FLIGHTS = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [[33.80, 27.18], [6.77, 51.29]]},
            "properties": {
                "id": 7, "from_code": "HRG", "to_code": "DUS", "from_name": "Hurghada", "to_name": "Düsseldorf",
                "airline_name": "Condor", "flight_number": "DE1453", "flight_date": "2026-12-12",
                "departure_time": "2026-12-12T09:10:00Z", "arrival_time": "2026-12-12T14:05:00Z",
                "distance_km": 3420.4,
            },
        },
        {"type": "Feature", "geometry": {"coordinates": []}, "properties": {"id": 8, "flight_date": "2026-12-03"}},
        {"type": "Feature", "properties": {"id": 9}},
    ],
}


def test_normalize_flights():
    flights = parsing.normalize_flights(FLIGHTS)
    assert [f["id"] for f in flights] == ["flight-8", "flight-7"]
    date_only, f = flights
    assert date_only["start"] == datetime(2026, 12, 3, tzinfo=timezone.utc) and date_only["end"] is None
    assert date_only["duration_min"] is None and date_only["avg_speed"] is None
    assert f["mode"] == "flying" and f["km"] == 3420.4 and f["duration_min"] == 295
    assert f["avg_speed"] == round(3420.4 / (295 / 60), 1)
    assert f["flight"]["from"] == "HRG" and f["flight"]["number"] == "DE1453"
    # straight line from the API becomes a great-circle arc that keeps both ends
    assert len(f["coordinates"]) == parsing.FLIGHT_ARC_STEPS + 1
    assert f["coordinates"][0] == [33.8, 27.18] and f["coordinates"][-1] == [6.77, 51.29]
    assert parsing.normalize_flights(None) == [] and parsing.normalize_flights([]) == []


def test_merge_flights_drops_tracks_inside_a_flight():
    flight = parsing.normalize_flights(FLIGHTS)[1]
    taxi, in_air, home = (
        {"start": datetime(2026, 12, 12, a, tzinfo=timezone.utc), "end": datetime(2026, 12, 12, b, tzinfo=timezone.utc), "km": 5}
        for a, b in ((7, 8), (10, 11), (15, 16))
    )
    merged = parsing.merge_flights([taxi, in_air, home], [flight])
    assert merged == [taxi, flight, home]
    assert parsing.merge_flights([taxi], []) == [taxi]


def test_airport_short():
    assert parsing.airport_short("Hurghada International Airport") == "Hurghada"
    assert parsing.airport_short("Düsseldorf Airport") == "Düsseldorf"
    assert parsing.airport_short("Flughafen Köln/Bonn") == "Köln/Bonn"
    assert parsing.airport_short("London Heathrow Airport") == "London Heathrow"
    assert parsing.airport_short("Airport") == "Airport"
    assert parsing.airport_short(None) is None


def test_merge_trip_keeps_the_first_days():
    old = {"countries": [{"code": "DE"}, {"code": "AT"}], "cities": ["Köln", "Wien"], "farthest_km": 900.0,
           "destination": "Wien", "country": "Österreich", "country_code": "AT", "flag": "🇦🇹", "days": 5}
    new = {"countries": [{"code": "AT"}, {"code": "IT"}], "cities": ["Wien", "Triest"], "farthest_km": 800.0,
           "destination": "Triest", "country": "Italien", "country_code": "IT", "flag": "🇮🇹", "days": 12}
    out = parsing.merge_trip(old, new)
    assert [c["code"] for c in out["countries"]] == ["DE", "AT", "IT"]
    assert out["cities"] == ["Köln", "Wien", "Triest"]
    assert out["destination"] == "Wien" and out["farthest_km"] == 900.0 and out["days"] == 12
    assert parsing.merge_trip(old, {**new, "farthest_km": 1200.0})["destination"] == "Triest"


def test_photo_time_and_visit_center():
    [photo] = parsing.normalize_photos([{"id": "a", "localDateTime": "2026-12-24T00:30:00.000Z", "capturedAt": "2026-12-23T23:30:00.000Z"}])
    assert photo["taken"] == datetime(2026, 12, 23, 23, 30, tzinfo=timezone.utc)
    [visit] = parsing.normalize_visits([{"id": 1, "started_at": "2026-12-23T10:00:00Z", "ended_at": "2026-12-23T11:00:00Z",
                                        "place": None, "center": {"latitude": 51.1, "longitude": 6.9}}])
    assert (visit["latitude"], visit["longitude"], visit["place_id"]) == (51.1, 6.9, None)
