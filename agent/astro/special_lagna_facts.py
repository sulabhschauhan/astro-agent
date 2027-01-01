"""Astro Agent -- SPECIAL (WEALTH) LAGNA facts composer (A4a, Path B).

Restates the Sree Lagna + Indu Lagna wealth points (agent/calculations/jaimini/
wealth_lagnas.py; both oracle-validated against published worked examples) into
a compact fact-block entry. Chart-FIXED (natal points), so composed in
build_static_facts like shadbala/bhava_bala. Additive context; a declared
`unfittable` concept -- no predicate, no gate Requirement. FAIL-SOFT -> {}.

Python 3.11.
"""
from __future__ import annotations

import logging

from agent.calculations.jaimini.wealth_lagnas import (
    compute_indu_lagna, compute_sree_lagna,
)

logger = logging.getLogger(__name__)

__all__ = ["build_special_lagna_facts"]

_NOTE = ("Sree Lagna and Indu Lagna are classical WEALTH points -- read like a "
         "lagna for prosperity (planets placed on or aspecting the point, and "
         "the strength/placement of its sign lord). Additive context for wealth "
         "questions; never a standalone verdict.")


def build_special_lagna_facts(chart: dict) -> dict:
    """Reshape the Sree + Indu Lagna points for `chart` (calculate_chart output).

    Returns {"sree_lagna": {sign, degree_in_sign},
             "indu_lagna": {sign, degree_in_sign}, "note": str} or {} (fail-soft).
    """
    try:
        meta = chart.get("meta") or {}
        lagna_lon = meta["asc_lon_sidereal"]
        moon_lon = chart["planetary_positions"]["Moon"]["longitude"]
        sree = compute_sree_lagna(lagna_lon, moon_lon)
        indu = compute_indu_lagna(lagna_lon, moon_lon)
        return {
            "sree_lagna": {"sign": sree["sign"],
                           "degree_in_sign": sree["degree_in_sign"]},
            "indu_lagna": {"sign": indu["sign"],
                           "degree_in_sign": indu["degree_in_sign"]},
            "note": _NOTE,
        }
    except Exception as exc:  # fail-soft: wealth-point context is optional
        logger.warning(
            "build_special_lagna_facts failed; omitting special_lagnas: %s", exc)
        return {}
