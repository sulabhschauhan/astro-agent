"""Tests for the A3 current-transits composer + render + the no-ranker guard.

as_of is PINNED (the block changes day to day); these pin shape, slow-only
filtering, determinism, fail-soft, the render, and -- critically -- that
current_transits NEVER reaches the timing ranker (S187).
"""
from __future__ import annotations

import datetime as _dt

from agent.astro import capability_gate, pipeline, timing_ranker
from agent.astro.current_transit_facts import build_current_transit_facts
from agent.astro.static_facts import build_static_facts
from agent.chart_calculator import calculate_chart

_AS_OF = _dt.date(2027, 1, 1)
_SLOW = {"Saturn", "Jupiter", "Rahu", "Ketu"}


def _chart():
    return calculate_chart("CT", "1990-01-01", "10:00", "Delhi, India")


def test_gate_declares_current_transits():
    assert "current_transits" in capability_gate.FACT_BLOCK_PROVIDES


def test_shape_slow_only_and_fields():
    chart = _chart()
    cf = build_static_facts(chart)
    ct = build_current_transit_facts(chart, cf, as_of=_AS_OF)
    assert ct and ct["as_of"] == "2027-01-01"
    assert {t["planet"] for t in ct["transits"]} <= _SLOW
    assert ct["transits"]  # slow planets always present
    for t in ct["transits"]:
        assert 1 <= t["house_from_lagna"] <= 12 and 1 <= t["house_from_moon"] <= 12
        assert set(t) >= {"planet", "sign", "house_from_lagna", "house_from_moon",
                          "retrograde", "conjunct_natal", "aspects_natal_planets",
                          "aspects_natal_houses"}
        # a transit planet never "aspects"/"conjuncts" by self-sign -> its own
        # sign can't appear as a conjunction of itself (sanity on occupancy)
        assert isinstance(t["conjunct_natal"], list)
    assert "not" in ct["note"].lower() and "time" in ct["note"].lower()


def test_no_scores_or_strength_fields():
    chart = _chart()
    ct = build_current_transit_facts(chart, build_static_facts(chart), as_of=_AS_OF)
    for t in ct["transits"]:
        assert not any(k in t for k in ("score", "rank", "strength", "weight"))


def test_deterministic_for_fixed_as_of():
    chart = _chart()
    cf = build_static_facts(chart)
    a = build_current_transit_facts(chart, cf, as_of=_AS_OF)
    b = build_current_transit_facts(chart, cf, as_of=_AS_OF)
    assert a == b


def test_failsoft_on_bad_chart():
    assert build_current_transit_facts({}, {}, as_of=_AS_OF) == {}


def test_fact_block_renders_when_present_absent_otherwise():
    chart = _chart()
    cf = build_static_facts(chart)
    assert "CURRENT TRANSITS" not in pipeline._fact_block(cf)   # static block: absent
    cf2 = dict(cf, current_transits=build_current_transit_facts(chart, cf, as_of=_AS_OF))
    fb = pipeline._fact_block(cf2)
    assert "CURRENT TRANSITS" in fb and "as of 2027-01-01" in fb
    assert "to time or rank when events happen" in fb


def test_current_transits_never_reaches_the_ranker():
    """The S187 boundary: adding current_transits to the facts must NOT change
    any timing ranking (the ranker reads chart_facts['transits'], never this)."""
    chart = _chart()
    cf = build_static_facts(chart)
    ct = build_current_transit_facts(chart, cf, as_of=_AS_OF)
    for houses in ([7, 2, 11], [2, 10, 6, 11]):
        base = timing_ranker.render_ranking(timing_ranker.build_timing_ranking(cf, houses))
        with_ct = timing_ranker.render_ranking(
            timing_ranker.build_timing_ranking(dict(cf, current_transits=ct), houses))
        assert base == with_ct
