"""Lal Kitab chart states -- Stage 1 (pious, blind). Deterministic, no ephemeris.

Source: Goswami/Vashisth, "Lal Kitab", 1952 ed., Ch.2 defs 27-30 (pp.80-81).

PIOUS (def 29): if (Rahu or Ketu is WITH the Moon, same house) AND (Saturn is
  WITH Jupiter, same house), the three evil planets (Saturn/Rahu/Ketu) give NO
  malefic effect and all planets read as pious. The book's H4/H11 wording is an
  example it generalises to "...or any other H. along with Moon / with Jupiter".

BLIND (def 27): if House 10 is vitiated, ALL planets read "like the blind".
  Two vitiations: (a) a DEBILITATED planet in H10 -- BUILT (via dignity), and
  (b) mutual-ENEMY planets in H10 -- DEFERRED (needs the LK friendship engine;
  flagged in the output as `enmity_branch_checked: False`).

DEFERRED, not built (recorded so a later session doesn't re-derive blindly):
  - Half-Blind (def 28): the book gives ONE example ("4th Sun + 7th Saturn")
    with no general rule -- unsafe to generalise (Validation-Source).
  - Companion (def 30): blocked on a fixed-house contradiction -- the companion
    example says "Sun's fixed H. is No.5" while the significator list (book +
    web) says Sun -> H1. Resolve the fixed-house-for-companion definition first.

Parameters only; the MEANING of a state is corpus doctrine. Python 3.11.
"""
from __future__ import annotations
from typing import Mapping

__all__ = ["is_pious", "is_blind"]


def _house_of(planet_house: Mapping[str, int], planet: str):
    h = planet_house.get(planet)
    return int(h) if isinstance(h, int) else None


def is_pious(planet_house: Mapping[str, int]) -> dict:
    """Pious-chart test (def 29): (Rahu|Ketu with Moon) AND (Saturn with Jupiter)."""
    moon = _house_of(planet_house, "Moon")
    jup = _house_of(planet_house, "Jupiter")
    sat = _house_of(planet_house, "Saturn")
    rahu = _house_of(planet_house, "Rahu")
    ketu = _house_of(planet_house, "Ketu")
    node_with_moon = moon is not None and (rahu == moon or ketu == moon)
    sat_with_jup = jup is not None and sat == jup
    pious = bool(node_with_moon and sat_with_jup)
    return {"pious": pious,
            "node_with_moon": node_with_moon,
            "saturn_with_jupiter": sat_with_jup}


def is_blind(planet_house: Mapping[str, int], dignities: Mapping[str, str]) -> dict:
    """Blind-chart test (def 27): H10 vitiated -> all planets blind.
    BUILT branch: a debilitated planet in H10. Enmity branch deferred."""
    in_h10 = [p for p, h in planet_house.items() if h == 10]
    debil_in_h10 = [p for p in in_h10 if dignities.get(p) == "debilitated"]
    return {"blind": bool(debil_in_h10),
            "reason": (f"debilitated planet(s) in H10: {debil_in_h10}"
                       if debil_in_h10 else "H10 not vitiated by a debilitated planet"),
            "planets_in_h10": in_h10,
            "enmity_branch_checked": False}  # deferred: needs LK friendship
