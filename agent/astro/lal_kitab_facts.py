"""Lal Kitab fact composer (Stage 0: ancestral debts).

Thin adapter between the assembled fact block and the deterministic Lal Kitab
debt detector (agent.calculations.lal_kitab.debts). CHART-FIXED -- reads the
restated planet_positions, so it composes in build_static_facts and is
cacheable. Fail-soft via static_facts._compose: a failure costs only this fact
class, never the answer.

PARAMETERS ONLY: which debts fire + the triggering planets + the source page.
The MEANING of each debt is corpus doctrine (data/lal_kitab_debts_corpus.txt),
applied by the interpreter -- never a verdict and never a remedy here.

Python 3.11.
"""
from __future__ import annotations

from agent.calculations.lal_kitab.debts import detect_debts

__all__ = ["build_lal_kitab_facts"]


def build_lal_kitab_facts(chart_facts: dict) -> dict:
    """Detect Lal Kitab debts from the assembled block's planet_positions.

    Returns {} when placements are absent (honest absence). Otherwise the
    detector's dict: {"debts": [...], "father_debt_indicator": bool,
    "errors": [...]}.
    """
    positions = chart_facts.get("planet_positions") or {}
    planet_house = {
        p: pos["house"]
        for p, pos in positions.items()
        if isinstance(pos, dict) and isinstance(pos.get("house"), int)
    }
    if not planet_house:
        return {}
    return detect_debts(planet_house)
