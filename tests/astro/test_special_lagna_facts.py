"""Tests for the A4a special-wealth-lagna fact class: composer + render + gate."""
from __future__ import annotations

from agent.astro import capability_gate, pipeline
from agent.astro.special_lagna_facts import build_special_lagna_facts
from agent.astro.static_facts import build_static_facts
from agent.chart_calculator import calculate_chart

_SIGNS = {"Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra",
          "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"}


def _chart():
    return calculate_chart("SL", "1990-01-01", "10:00", "Delhi, India")


def test_gate_declares_special_lagnas():
    assert "special_lagnas" in capability_gate.FACT_BLOCK_PROVIDES


def test_build_shape():
    out = build_special_lagna_facts(_chart())
    assert set(out) >= {"sree_lagna", "indu_lagna", "note"}
    for k in ("sree_lagna", "indu_lagna"):
        assert out[k]["sign"] in _SIGNS
        assert 0.0 <= out[k]["degree_in_sign"] < 30.0


def test_failsoft_on_bad_chart():
    assert build_special_lagna_facts({}) == {}


def test_fact_block_renders_when_present_absent_otherwise():
    cf = build_static_facts(_chart())
    fb = pipeline._fact_block(cf)
    assert "Wealth points (special lagnas)" in fb
    assert "Sree Lagna in" in fb and "Indu (Dhana) Lagna in" in fb
    minimal = {"ascendant_sign": "Aries",
               "lord_house_map": {h: (h % 12) + 1 for h in range(1, 13)}}
    assert "Wealth points (special lagnas)" not in pipeline._fact_block(minimal)
