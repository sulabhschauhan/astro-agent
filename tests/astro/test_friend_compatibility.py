"""Tests for agent.astro.friend_compatibility (S175 friendship synastry).

Offline only (calculate_chart is pure ephemeris -- no API). The load-bearing
contracts, in order of importance:
  1. NO composite number is ever emitted (no score/total/out_of anywhere) --
     the design forbids a fabricated, un-oracle-able friendship number.
  2. Yoni and Nadi are NEVER computed or surfaced (marriage-only kootas).
  3. House overlays are reliable ONLY when both birth times are confident.
  4. The chart -> KootaNatalInfo bridge matches Path A's exactly (parity).
  5. Output is deterministic for fixed inputs.
"""
from __future__ import annotations

import pytest

from agent.astro.friend_compatibility import (
    FRIENDSHIP_PLANETS,
    build_friend_compatibility,
    render_friend_compatibility,
)
from agent.chart_calculator import calculate_chart

_FORBIDDEN_NUMBER_KEYS = {
    "score", "total", "total_score", "out_of", "max_score",
    "points", "guna", "gunas", "percent", "percentage",
}


def _sulabh_chart() -> dict:
    return calculate_chart("Sulabh", "6 Apr 1988", "00:30", "Calcutta, India")


def _surbhi_chart() -> dict:
    return calculate_chart("Surbhi", "11 Sep 1992", "10:30", "Patna, India")


def _walk(obj):
    """Yield (key, value) for every mapping entry, recursively."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k, v
            yield from _walk(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _walk(v)


def _all_strings(obj):
    for _, v in _walk({"_": obj}):
        if isinstance(v, str):
            yield v


# ── 1. No composite number anywhere ─────────────────────────────────────────

def test_no_composite_number_key_in_facts():
    facts = build_friend_compatibility(_sulabh_chart(), _surbhi_chart())
    bad = [k for k, _ in _walk(facts)
           if isinstance(k, str) and k.lower() in _FORBIDDEN_NUMBER_KEYS]
    assert bad == [], f"forbidden composite-number key(s) leaked: {bad}"


def test_no_composite_number_key_in_rendered_view():
    facts = build_friend_compatibility(_sulabh_chart(), _surbhi_chart())
    view = render_friend_compatibility(facts)
    bad = [k for k, _ in _walk(view)
           if isinstance(k, str) and k.lower() in _FORBIDDEN_NUMBER_KEYS]
    assert bad == []


def test_rendered_strings_never_show_a_score_fraction():
    facts = build_friend_compatibility(_sulabh_chart(), _surbhi_chart())
    view = render_friend_compatibility(facts)
    for s in _all_strings(view):
        low = s.lower()
        assert "/36" not in s
        assert "out of" not in low
        assert "guna" not in low  # no marriage-score vocabulary leaks to the user


# ── 2. Yoni / Nadi never present ─────────────────────────────────────────────

def test_marriage_only_kootas_never_surface():
    facts = build_friend_compatibility(_sulabh_chart(), _surbhi_chart())
    kootas = {s["koota"] for s in facts["core_signals"] + facts["secondary_signals"]}
    assert "Yoni" not in kootas
    assert "Nadi" not in kootas
    for s in _all_strings(facts):
        assert "yoni" not in s.lower()
        assert "nadi" not in s.lower()


def test_core_signals_are_graha_maitri_and_gana():
    facts = build_friend_compatibility(_sulabh_chart(), _surbhi_chart())
    core = {s["koota"] for s in facts["core_signals"]}
    assert core == {"GrahaMaitri", "Gana"}
    assert all(s["tier"] == "core" for s in facts["core_signals"])


# ── 3. House-overlay reliability gating ──────────────────────────────────────

def test_overlays_reliable_when_both_times_confident():
    facts = build_friend_compatibility(
        _sulabh_chart(), _surbhi_chart(),
        a_time_confident=True, b_time_confident=True,
    )
    ov = facts["overlays"]
    assert ov["reliable"] is True
    for sig in ov["signals"]:
        assert sig["house"] in (3, 11)
        assert sig["from"] in ("a", "b") and sig["to"] in ("a", "b")
        assert sig["planet"] in FRIENDSHIP_PLANETS


def test_overlays_withheld_when_a_time_is_unconfident():
    facts = build_friend_compatibility(
        _sulabh_chart(), _surbhi_chart(),
        a_time_confident=False, b_time_confident=True,
    )
    assert facts["overlays"]["reliable"] is False
    assert facts["overlays"]["signals"] == []
    view = render_friend_compatibility(facts)
    assert any("birth time" in c.lower() for c in view["caveats"])


# ── 4. Bridge parity with Path A ─────────────────────────────────────────────

def test_bridge_matches_path_a_exactly():
    from agent.astro.friend_compatibility import _koota_natal_info_from_chart
    from agent.infra.chart_profile import (
        _koota_natal_info_from_chart as _profile_bridge,
    )
    chart = _sulabh_chart()
    mine = _koota_natal_info_from_chart(chart)
    theirs = _profile_bridge(chart)
    assert mine.moon_sign == theirs.moon_sign
    assert mine.nakshatra == theirs.nakshatra
    assert mine.moon_longitude == pytest.approx(theirs.moon_longitude, abs=1e-9)


# ── 5. Determinism + shape ───────────────────────────────────────────────────

def test_deterministic_for_fixed_inputs():
    a, b = _sulabh_chart(), _surbhi_chart()
    assert build_friend_compatibility(a, b) == build_friend_compatibility(a, b)


def test_render_has_headline_and_one_line():
    facts = build_friend_compatibility(_sulabh_chart(), _surbhi_chart())
    view = render_friend_compatibility(facts)
    assert view["headline"] and isinstance(view["headline"], str)
    assert view["one_line"] and isinstance(view["one_line"], str)
    assert "disclaimer" not in view  # the reflective-not-fact line was removed
    for s in facts["core_signals"]:
        assert s["valence"] in ("strong", "good", "mixed", "friction")
