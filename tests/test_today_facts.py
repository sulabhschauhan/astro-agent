"""Offline unit tests for the deterministic Today engine (S178, Phase 3.1).

Guards the honesty posture (weather, not forecast), determinism, the days-ahead
strip, event surfacing, and graceful failure. Uses real ephemeris (gochara) at a
FIXED date, so the output is deterministic.
"""
from datetime import date

from agent.astro.today_facts import build_today_view

# Synthetic chart with the fields build_today_view reads: natal ascendant + Moon
# longitude (sidereal) + a dasha block. Transit positions come from real
# ephemeris at the fixed as_of.
CHART = {
    "meta": {"asc_lon_sidereal": 250.0},
    "planetary_positions": {"Moon": {"longitude": 220.0}},
    "dasha": {"current_mahadasha": {"lord": "Ketu", "end": "2027"},
              "current_antardasha": {"lord": "Venus", "end": "28 Feb 2027"},
              "next_5_antardashas": [{"lord": "Sun"}]},
}
AS_OF = date(2026, 12, 3)
QUALITIES = {"good", "steady", "tender", "low"}


def test_structure_and_determinism():
    a = build_today_view(CHART, as_of=AS_OF, days=7)
    b = build_today_view(CHART, as_of=AS_OF, days=7)
    assert a == b                       # deterministic
    assert a["date"] == "2026-12-03"
    card = a["card"]
    assert card["headline"] and card["body"] and card["do"]
    assert "Moon in your" in card["why"]  # jargon lives ONLY in the optional why
    assert card["dasha_line"] and "Ketu" in card["dasha_line"]


def test_days_ahead_strip():
    v = build_today_view(CHART, as_of=AS_OF, days=10)
    assert len(v["days_ahead"]) == 10
    for d in v["days_ahead"]:
        assert d["quality"] in QUALITIES
        assert d["date"] and d["weekday"] and d["note"]
    # dates are consecutive from as_of
    assert v["days_ahead"][0]["date"] == "2026-12-03"
    assert v["days_ahead"][1]["date"] == "2026-12-04"


def test_disclaimer_is_weather_not_forecast():
    d = build_today_view(CHART, as_of=AS_OF)["disclaimer"].lower()
    assert "weather" in d and "not a forecast" in d
    assert "changes each day" in d  # must NOT read as "your reading never changes"


def test_events_surface_dasha_change():
    evs = build_today_view(CHART, as_of=AS_OF)["events"]
    kinds = {e["kind"] for e in evs}
    assert "dasha" in kinds
    dasha_ev = next(e for e in evs if e["kind"] == "dasha")
    assert "Sun" in dasha_ev["text"] and "28 Feb 2027" in dasha_ev["text"]


def test_no_number_or_score():
    v = build_today_view(CHART, as_of=AS_OF)
    assert "score" not in v and "score" not in v["card"]


def test_graceful_on_missing_inputs():
    assert build_today_view({}) == {}
    assert build_today_view({"meta": {"asc_lon_sidereal": 250.0}}) == {}  # no Moon
