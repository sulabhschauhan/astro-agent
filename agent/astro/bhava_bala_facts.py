"""Astro Agent -- BHAVA BALA FACTS composer (Path B).

Composes the already-validated Bhava Bala (house-strength) totals into a
compact fact-block entry, exactly like shadbala_facts: the CALLER attaches the
result onto chart_facts["bhava_bala"] after calculate_chart(), and
pipeline._fact_block renders it. `chart_facts` stays a pure restatement; this
module owns the reshape.

RESTATE, NEVER RECOMPUTE (S124). All 3 Bhava Bala sub-components (bhavadhipati,
bhava_dig, bhava_drishti) are computed and validated in
agent/calculations/strength/bhava_bala.py (bhava_drishti 48/48 houses vs
AstroSage, 4 charts). This module only assembles the engine's inputs the same
way agent/infra/chart_profile.py does for Path A and reshapes the output.

WHY a second casing bridge: compute_bhava_bala_totals needs Title-case shadbala
virupas, whole-sign house signs, Porphyry cusps and the 7 classical planets'
sidereal longitudes -- none of which sit precomputed on the Path B chart (only
Path A's career_strength path computed bhava bala before). docs/
KNOWN_SOURCE_DIVERGENCES_V1.md calls chart_profile's lowercase->Title bridge
"the single conversion point"; this is the Path B analogue of that same bridge,
kept deliberately identical (see chart_profile.py career_strength block).

Bhava Bala is a declared `unfittable` concept (like shadbala / ashtakavarga):
it carries NO verification predicate and NO capability-gate Requirement. It is
additive house-strength context, so the silence gate types any claim resting on
it as `unfittable` and ships it hedged.

FAIL-SOFT. Any failure costs the house-strength block, never the answer:
returns {} and never raises. Same posture as shadbala_facts.

Python 3.11.
"""
from __future__ import annotations

import logging

import swisseph as swe  # attribute-style access only (CLAUDE.md ephemeris lock)

from agent.calculations.strength.shadbala_totals import compute_shadbala_totals
from agent.calculations.strength.bhava_bala import compute_bhava_bala_totals
from agent.calculations.helpers import ephemeris
from agent.chart_calculator import compute_porphyry_house_cusps

logger = logging.getLogger(__name__)

__all__ = ["build_bhava_bala_facts"]

# The 7 classical grahas, Title-case -- the casing contract compute_bhava_bala_
# totals expects for shadbala_totals and planet_lons. Mirrors
# chart_profile._CAREER_PLANET_SWE_IDS (Bhava Drishti is defined for the 7
# physical grahas only; no Rahu/Ketu).
_SWE_IDS: dict[str, int] = {
    "Sun": swe.SUN, "Moon": swe.MOON, "Mars": swe.MARS,
    "Mercury": swe.MERCURY, "Jupiter": swe.JUPITER,
    "Venus": swe.VENUS, "Saturn": swe.SATURN,
}

# A short PROMPT-facing caveat. The engine's own `caveat` is developer
# provenance ("Session 53", "CITATION ...") -- not for the interpreter.
_CAVEAT = (
    "House strength (Bhava Bala) is a RELATIVE ranking of the 12 houses for "
    "this chart -- which life-areas are best/least fortified, not an absolute "
    "verdict. Additive context; never a standalone prediction."
)


def build_bhava_bala_facts(chart: dict) -> dict:
    """Reshape compute_bhava_bala_totals() output into a compact fact-block entry.

    Args:
        chart: output of calculate_chart(). Read-only; not mutated.

    Returns:
        {"houses": {<1-12>: {"rupa": float, "rank": int}},
         "strongest": <house, rank 1>, "weakest": <house, rank 12>,
         "caveat": <str>}
        or {} on any failure (fail-soft).
    """
    try:
        # INPUTS -- assembled exactly as chart_profile.py's career_strength block
        # (the one existing, validated recipe). Any missing piece -> fail-soft {}.
        shadbala = compute_shadbala_totals(chart)
        if not isinstance(shadbala, dict) or not shadbala:
            return {}
        # lowercase(shadbala_totals) -> Title-case(bhava_bala) virupa bridge.
        shadbala_titlecase = {
            p.capitalize(): shadbala[p]["shadbala_virupa"] for p in shadbala
        }

        house_signs = {
            entry["house"]: entry["sign"]
            for entry in chart["house_lord_mapping"]
        }
        jd_ut = chart["meta"]["jd_ut"]
        house_cusps = compute_porphyry_house_cusps(
            jd_ut,
            chart["birth_details"]["lat"],
            chart["birth_details"]["lon"],
        )
        planet_lons = {
            name: ephemeris.sidereal_longitude(jd_ut, swe_id)
            for name, swe_id in _SWE_IDS.items()
        }

        totals = compute_bhava_bala_totals(
            house_signs, shadbala_titlecase, house_cusps, planet_lons
        )

        # Bhava Bala is defined for exactly 12 houses; a different count means a
        # malformed result -- drop the block rather than ship a partial one.
        if not isinstance(totals, dict) or len(totals) != 12:
            return {}

        houses = {
            h: {"rupa": row["total_rupa"], "rank": row["rank"]}
            for h, row in totals.items()
        }
        by_rank = sorted(houses.items(), key=lambda kv: kv[1]["rank"])
        return {
            "houses": houses,
            "strongest": by_rank[0][0],
            "weakest": by_rank[-1][0],
            "caveat": _CAVEAT,
        }
    except Exception as exc:  # fail-soft: house-strength block is optional context
        logger.warning(
            "build_bhava_bala_facts failed; omitting bhava_bala: %s", exc)
        return {}
