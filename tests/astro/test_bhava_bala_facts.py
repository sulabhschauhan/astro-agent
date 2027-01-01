"""Tests for the A1 Bhava Bala fact-block wiring: composer + render + gate.

Mirrors test_shadbala_facts.py. The composer assembles its engine inputs itself
(shadbala totals + Porphyry cusps + planet lons) and then calls
compute_bhava_bala_totals, so all four are monkeypatched to trivial stand-ins;
the reshape + fail-soft + render are what these tests pin.
"""
from __future__ import annotations

from agent.astro import pipeline, capability_gate
from agent.astro import bhava_bala_facts
from agent.astro.bhava_bala_facts import build_bhava_bala_facts

# house 1 strongest (rank 1) .. house 12 weakest (rank 12); total_rupa descending.
_FAKE_BB = {
    h: {"total_rupa": round(6.0 - (h - 1) * 0.2, 2), "rank": h}
    for h in range(1, 13)
}

_FAKE_SB = {
    p: {"shadbala_virupa": 300.0}
    for p in ("sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn")
}

_CHART = {
    "house_lord_mapping": [{"house": h, "sign": "Aries"} for h in range(1, 13)],
    "meta": {"jd_ut": 2451545.0},
    "birth_details": {"lat": 22.5, "lon": 88.3},
}


def _patch_inputs(monkeypatch):
    """Make the input-gathering calls succeed with trivial stand-ins."""
    monkeypatch.setattr(bhava_bala_facts, "compute_shadbala_totals",
                        lambda c: dict(_FAKE_SB))
    monkeypatch.setattr(bhava_bala_facts, "compute_porphyry_house_cusps",
                        lambda jd, lat, lon: {h: 0.0 for h in range(1, 13)})
    monkeypatch.setattr(bhava_bala_facts.ephemeris, "sidereal_longitude",
                        lambda jd, swe_id: 0.0)


def _min_facts(**extra):
    f = {"ascendant_sign": "Aries",
         "lord_house_map": {h: (h % 12) + 1 for h in range(1, 13)}}
    f.update(extra)
    return f


def test_capability_gate_declares_bhava_bala():
    assert "bhava_bala" in capability_gate.FACT_BLOCK_PROVIDES


def test_build_bhava_bala_facts_shape(monkeypatch):
    _patch_inputs(monkeypatch)
    monkeypatch.setattr(bhava_bala_facts, "compute_bhava_bala_totals",
                        lambda hs, sb, hc, pl: dict(_FAKE_BB))
    out = build_bhava_bala_facts(_CHART)
    assert set(out["houses"]) == set(range(1, 13))
    assert out["strongest"] == 1 and out["weakest"] == 12
    assert out["houses"][1]["rupa"] == 6.0 and out["houses"][1]["rank"] == 1
    assert out["caveat"].startswith("House strength (Bhava Bala) is a RELATIVE")


def test_build_bhava_bala_facts_failsoft(monkeypatch):
    _patch_inputs(monkeypatch)
    def _boom(hs, sb, hc, pl): raise RuntimeError("bad inputs")
    monkeypatch.setattr(bhava_bala_facts, "compute_bhava_bala_totals", _boom)
    assert build_bhava_bala_facts(_CHART) == {}


def test_build_bhava_bala_facts_failsoft_on_input(monkeypatch):
    # An upstream input failure (e.g. cusps) also costs only the block.
    _patch_inputs(monkeypatch)
    def _boom(jd, lat, lon): raise RuntimeError("no cusps")
    monkeypatch.setattr(bhava_bala_facts, "compute_porphyry_house_cusps", _boom)
    assert build_bhava_bala_facts(_CHART) == {}


def test_build_bhava_bala_facts_rejects_partial(monkeypatch):
    _patch_inputs(monkeypatch)
    monkeypatch.setattr(bhava_bala_facts, "compute_bhava_bala_totals",
                        lambda hs, sb, hc, pl: {1: _FAKE_BB[1]})  # only 1 house
    assert build_bhava_bala_facts(_CHART) == {}


def test_fact_block_renders_bhava_bala(monkeypatch):
    _patch_inputs(monkeypatch)
    monkeypatch.setattr(bhava_bala_facts, "compute_bhava_bala_totals",
                        lambda hs, sb, hc, pl: dict(_FAKE_BB))
    facts = _min_facts(bhava_bala=build_bhava_bala_facts(_CHART))
    fb = pipeline._fact_block(facts)
    assert "House strength (Bhava Bala)" in fb
    assert "Strongest house: 1. Weakest house: 12." in fb
    assert "House 1: 6.0 Rupas, rank 1/12" in fb


def test_fact_block_no_bhava_bala_section_when_absent():
    assert "House strength (Bhava Bala)" not in pipeline._fact_block(_min_facts())
