"""Year Ahead (Varshaphal) tab: the deterministic view + the plain-English reading.

Offline: the ephemeris-dependent pravesh is monkeypatched (the 2025 JHora oracle
fixture, same as test_varshaphal_facts), and the reading LLM is injected (no
network). Pins: the view is jargon-free and forward-looking; the reading
translates the signals with no score; both fail-open contracts.
"""
import datetime as dt

import pytest

import agent.astro.varshaphal_facts as vf
from agent.astro.year_ahead_facts import build_year_ahead_view
from agent.astro import year_ahead_reading as YA

# 2025 annual D1 sidereal longitudes (JHora oracle) -- year-lord Venus, Muntha Capricorn.
_P2025 = {"Sun": 352.5157, "Moon": 96.9617, "Mars": 91.2008, "Mercury": 332.6795,
          "Jupiter": 52.6177, "Venus": 331.3412, "Saturn": 330.9149,
          "Rahu": 332.2419, "Ketu": 152.2419}
_ASC2025 = 96.4857
_JD2025 = 2460772.0


def _chart():
    tz = dt.timezone(dt.timedelta(hours=5, minutes=30))
    return {
        "meta": {"jd_ut": 2447257.27, "asc_lon_sidereal": 262.683,
                 "local_datetime": dt.datetime(1988, 4, 6, 0, 30, tzinfo=tz)},
        "birth_details": {"lat": 22.5667, "lon": 88.35},
        "planetary_positions": {"Moon": {"longitude": 212.2322}},
    }


def _patch(monkeypatch):
    def fake_pravesh(njd, lat, lon, year, cast_lat=None, cast_lon=None):
        jd = _JD2025 + (year - 2025) * 365.25
        return {"pravesh_jd_ut": jd, "ascendant_sid": _ASC2025,
                "planets_sid": dict(_P2025), "boundary_flag": False,
                "cast_place": {"lat": lat, "lon": lon}}
    monkeypatch.setattr(vf, "compute_varsha_pravesh", fake_pravesh)
    monkeypatch.setattr(vf, "_is_night", lambda *a, **k: False)


# --------------------------------------------------------------------------- #
# deterministic view                                                            #
# --------------------------------------------------------------------------- #

def test_view_has_plain_theme_focus_and_window(monkeypatch):
    _patch(monkeypatch)
    view = build_year_ahead_view(_chart(), as_of=dt.date(2025, 6, 1))
    assert view["year"] == 2025
    assert view["window"]["start"] and view["window"]["end"]
    # Year-lord Venus -> the relationships/comfort theme, in plain words.
    assert view["theme"]["lord"] == "Venus"
    assert "relationships" in view["theme"]["gloss"]
    # Muntha Capricorn in some house -> a plain life-area gloss.
    assert view["focus_area"]["sign"] == "Capricorn"
    assert view["focus_area"]["gloss"]
    assert view["disclaimer"]


def test_view_periods_are_forward_looking(monkeypatch):
    _patch(monkeypatch)
    view = build_year_ahead_view(_chart(), as_of=dt.date(2025, 6, 1))
    today = "2025-06-01"
    assert view["periods"], "expected current/upcoming annual periods"
    for p in view["periods"]:
        assert p["phase"] in ("current", "future")
        assert p["end"] >= today          # no past stretch surfaces
        assert p["lord"] and p["start"] and p["end"]


def test_view_carries_varshaphal_for_the_reading_but_is_jargon_free(monkeypatch):
    # The raw annual facts ride along under _varshaphal (the reading's input); the
    # user-facing fields must not leak technical pair notation / Sanskrit.
    _patch(monkeypatch)
    view = build_year_ahead_view(_chart(), as_of=dt.date(2025, 6, 1))
    assert "_varshaphal" in view and view["_varshaphal"].get("year") == 2025
    blob = " ".join(str(view[k]) for k in ("theme", "focus_area", "periods"))
    for jargon in ("ithasala", "Ithasala", "Muntha", "Varshaphal", "deeptamsa"):
        assert jargon not in blob


def test_view_empty_when_chart_unbuildable():
    # A chart missing everything the composer needs -> {} (web layer 400s), no raise.
    assert build_year_ahead_view({"meta": {}, "birth_details": {}}) == {}


# --------------------------------------------------------------------------- #
# LLM reading (injected)                                                        #
# --------------------------------------------------------------------------- #

_STUB_OUT = ("### The year in short\nA steady, relationship-warm year.\n\n"
             "### What's in focus\nConnections and what you value.\n\n"
             "### Timing through the year\nSpring opens gently; autumn asks for effort.\n\n"
             "### Keep in mind\nThese are tendencies to work with, not fixed fate.")


def _view_for_reading():
    return {
        "window": {"start": "2025-04-06", "end": "2026-04-05"},
        "theme": {"lord": "Venus", "gloss": "relationships, comfort and creativity"},
        "focus_area": {"house": 10, "sign": "Capricorn",
                       "gloss": "career, status and public life"},
        "periods": [
            {"lord": "Jupiter", "start": "2025-06-01", "end": "2025-09-01",
             "phase": "current", "gloss": "growth and opportunity"},
            {"lord": "Saturn", "start": "2025-09-01", "end": "2025-12-01",
             "phase": "future", "gloss": "steady effort and patience"},
        ],
        "_varshaphal": {"tajaka_aspects": {"ithasala": ["Sun-Venus (neutral, poorna)"],
                                           "radda": ["Venus-Saturn (Sa combust)"]}},
    }


def test_reading_parses_sections_and_sets_model():
    captured = {}

    def stub(system, user, *, model, reasoning_effort):
        captured["system"], captured["user"] = system, user
        return _STUB_OUT, {}

    out = YA.llm_year_ahead_reading(_view_for_reading(), llm=stub)
    titles = [s["title"] for s in out["sections"]]
    assert titles == ["The year in short", "What's in focus",
                      "Timing through the year", "Keep in mind"]
    assert out["model"] == YA.YEAR_AHEAD_READING_MODEL


def test_reading_prompt_has_signals_hardwon_nuance_and_no_number():
    captured = {}

    def stub(system, user, *, model, reasoning_effort):
        captured["user"] = user
        return _STUB_OUT, {}

    YA.llm_year_ahead_reading(_view_for_reading(), llm=stub)
    user = captured["user"]
    assert "relationships, comfort and creativity" in user      # theme gloss
    assert "career, status and public life" in user             # focus gloss
    assert "2025-06-01 to 2025-09-01" in user                   # timeline dates
    assert "HARD-WON" in user                                    # Radda nuance surfaced
    # No score/number leaks into the instruction content.
    assert "%" not in user and "score" not in user.lower()


def test_reading_raises_on_empty_view():
    with pytest.raises(ValueError):
        YA.llm_year_ahead_reading({"theme": {}, "focus_area": {}, "periods": []},
                                  llm=lambda *a, **k: ("x", {}))
