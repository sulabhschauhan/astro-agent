"""Lal Kitab fact composer (Stage 0 debts + Stage 1 dignity / states / father-debt).

Thin adapter between the assembled fact block and the deterministic Lal Kitab
engines (agent.calculations.lal_kitab.*). CHART-FIXED -- reads the restated
planet_positions, composes in build_static_facts, cacheable. Fail-soft via
static_facts._compose: a failure costs only this fact class, never the answer.

PARAMETERS ONLY. The MEANING of every item (debt, dignity, state) is corpus
doctrine, applied by the interpreter -- never a verdict and never a remedy here.
Stage 1 supersedes the Stage-0 narrow `father_debt_indicator` with the full
`father_debt` verdict (first/second degree detection + dignity confirm).

Python 3.11.
"""
from __future__ import annotations

from agent.calculations.lal_kitab.debts import detect_debts
from agent.calculations.lal_kitab.dignity import chart_dignities
from agent.calculations.lal_kitab.states import is_pious, is_blind
from agent.calculations.lal_kitab.father_debt import detect_father_debt

__all__ = ["build_lal_kitab_facts"]


def build_lal_kitab_facts(chart_facts: dict) -> dict:
    """Compose the Lal Kitab second-opinion facts from planet_positions.

    Returns {} when placements are absent (honest absence). Otherwise:
      {"debts": [...], "dignities": {planet: 'exalted'|'debilitated'|'neutral'},
       "states": {"pious": {...}, "blind": {...}},
       "father_debt": {"verdict": ..., ...}, "errors": [...]}.
    """
    positions = chart_facts.get("planet_positions") or {}
    planet_house = {
        p: pos["house"]
        for p, pos in positions.items()
        if isinstance(pos, dict) and isinstance(pos.get("house"), int)
    }
    if not planet_house:
        return {}
    debts = detect_debts(planet_house)
    dg = chart_dignities(planet_house)
    dignities = dg["dignities"]
    return {
        "debts": debts["debts"],
        "dignities": dignities,
        "states": {"pious": is_pious(planet_house),
                   "blind": is_blind(planet_house, dignities)},
        "father_debt": detect_father_debt(planet_house, dignities),
        "errors": sorted(set(debts["errors"]) | set(dg["errors"])),
    }
