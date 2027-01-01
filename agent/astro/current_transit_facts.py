"""Astro Agent -- CURRENT TRANSITS composer (A3, Path B).

PRESENT-CONDITIONS CONTEXT ONLY. Surfaces where the slow transit planets are
RIGHT NOW (as of today) relative to the natal chart: which house they transit
(from Lagna and from Moon), which natal planets/houses they aspect, and which
natal planets they sit WITH (occupancy/conjunction). This is "what's happening
now" colour for the interpreter -- it is NEVER a timing or window ranker.

HARD BOUNDARIES (do not cross):
- S187 proved transit is NOT a valid timing/window ranker. This block carries
  NO scores, counts or "strength" fields, is NEVER written into
  chart_facts["transits"] (the per-antardasha gochara the ranker reads), and is
  NEVER passed to timing_ranker. It only describes the present.
- DATED, so composed at ANSWER time under the key "current_transits" -- NOT in
  build_static_facts, where the fact_store cache would serve a STALE "current"
  sky (the S157 varshaphal lesson).

GOCHARA DOCTRINE (web-verified 2027-01-01): transit is read from the Moon, and
the SLOW planets carry the weight -- Saturn (~2.5y/sign), Jupiter (~1y),
Rahu/Ketu (~18mo) define a months-to-years "current phase". The fast planets
(Sun/Moon/Mercury/Venus, and Mars at ~6wk/sign) are too transient for a durable
"current conditions" snapshot, so they are filtered OUT -- at the COMPOSER, not
the calc: compute_transit_aspects stays faithful to the Session-20 all-9-grahas
lock, and the doctrine-backed narrowing lives here.

FAIL-SOFT: any failure costs this context block, never the answer -> {}.

Python 3.11.
"""
from __future__ import annotations

import datetime as _dt
import logging

import swisseph as swe  # attribute-style access only (CLAUDE.md ephemeris lock)

from agent.calculations.transits.gochara import compute_gochara
from agent.calculations.transits.transit_aspects import (
    SIGN_NAMES, compute_transit_aspects,
)

logger = logging.getLogger(__name__)

__all__ = ["build_current_transit_facts"]

# The slow planets that define a durable "current phase" (gochara doctrine).
_SLOW = ("Saturn", "Jupiter", "Rahu", "Ketu")


def _as_of_jd(as_of: _dt.date) -> float:
    # Noon UT on the date -- a slow planet's sign/house is stable across a day.
    return swe.julday(as_of.year, as_of.month, as_of.day, 12.0)


def build_current_transit_facts(chart: dict, chart_facts: dict,
                                as_of: _dt.date | None = None) -> dict:
    """Snapshot the slow transit planets' current relationship to the natal
    chart. Read-only; returns a compact dict or {} on any failure.
    """
    try:
        as_of = as_of or _dt.date.today()
        meta = chart.get("meta") or {}
        natal_asc = meta["asc_lon_sidereal"]
        natal_moon = chart["planetary_positions"]["Moon"]["longitude"]
        snap = compute_gochara(_as_of_jd(as_of), natal_asc, natal_moon)

        # Natal targets for the drishti math: every natal graha (by its sign)
        # and all 12 whole-sign houses (by the sign each occupies from lagna).
        pp = chart_facts.get("planet_positions") or {}
        natal_targets: list[tuple[str, str, str]] = []
        for name, row in pp.items():
            sign = (row or {}).get("sign")
            if sign in SIGN_NAMES:
                natal_targets.append(("natal_planet", name, sign))
        lagna_sign = (chart_facts.get("ascendant_sign")
                      or (chart.get("lagna_chart") or {}).get("ascendant"))
        if lagna_sign in SIGN_NAMES:
            li = SIGN_NAMES.index(lagna_sign)
            for h in range(1, 13):
                natal_targets.append(
                    ("natal_house", str(h), SIGN_NAMES[(li + h - 1) % 12]))

        aspects = compute_transit_aspects(snap, tuple(natal_targets))
        natal_sign_by_planet = {name: (row or {}).get("sign")
                                for name, row in pp.items()}

        transits: list[dict] = []
        for tp in snap.placements:
            if tp.planet_name not in _SLOW:
                continue
            tp_sign_name = SIGN_NAMES[tp.sign - 1]
            # Occupancy/conjunction (NOT drishti): natal grahas in the same sign.
            conj = sorted(p for p, s in natal_sign_by_planet.items()
                          if s == tp_sign_name)
            asp_planets = sorted({a.target_label for a in aspects
                                  if a.aspecting_planet == tp.planet_name
                                  and a.target_type == "natal_planet"})
            asp_houses = sorted({int(a.target_label) for a in aspects
                                 if a.aspecting_planet == tp.planet_name
                                 and a.target_type == "natal_house"})
            transits.append({
                "planet": tp.planet_name,
                "sign": tp_sign_name,
                "house_from_lagna": tp.house_from_lagna,
                "house_from_moon": tp.house_from_moon,
                "retrograde": tp.is_retrograde,
                "conjunct_natal": conj,
                "aspects_natal_planets": asp_planets,
                "aspects_natal_houses": asp_houses,
            })

        if not transits:
            return {}
        return {
            "as_of": as_of.isoformat(),
            "transits": transits,
            "note": (f"Present sky only (as of {as_of.isoformat()}): these "
                     "describe current conditions, NOT a schedule -- they are "
                     "not used to time or rank when events happen."),
        }
    except Exception as exc:  # fail-soft: current-conditions context is optional
        logger.warning(
            "build_current_transit_facts failed; omitting current_transits: %s",
            exc)
        return {}
