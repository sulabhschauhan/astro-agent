"""Lal Kitab chart states -- Stage 1 (pious, blind). Deterministic, no ephemeris.

Source: Goswami/Vashisth, "Lal Kitab", 1952 ed., Ch.2 defs 27-30 (pp.80-81).

PIOUS (def 29): if (Rahu or Ketu is WITH the Moon, same house) AND (Saturn is
  WITH Jupiter, same house), the three evil planets (Saturn/Rahu/Ketu) give NO
  malefic effect and all planets read as pious. The book's H4/H11 wording is an
  example it generalises to "...or any other H. along with Moon / with Jupiter".

BLIND (def 27): if House 10 is vitiated, ALL planets read "like the blind".
  Two vitiations, BOTH now built: (a) a DEBILITATED planet in H10 (via dignity),
  and (b) a mutual-ENEMY "blind combination" conjoined in H10. The enemy pairs
  are NOT the LK friendship table -- they are the book's OWN explicit enumeration
  ("Kinds of Horoscopes", p.208 footnote (a)), cross-checked against the
  Saturn-in-H10 reading (p.574). Full provenance + the Saturn "Rahu"->Mars
  correction (ratified S201) in data/lal_kitab/_doctrine/friendship.md.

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

# Def-27 "blind combinations": the book's EXPLICIT enumerated list of mutual-enemy
# pairs ("Kinds of Horoscopes", p.208 footnote (a)) -- NOT derived from the LK
# friendship table. Each entry maps a subject planet to the co-planets that, when
# CONJOINED with it in H10, form a blind combination; a pair fires when BOTH
# members sit in H10. Saturn's third co-planet reads "Rahu" in the p.208 print but
# is corrected to "Mars" (ratified S201): the book's own friendship table makes
# Saturn-Rahu friends, while its Saturn-in-H10 reading (p.574) + external LK
# sources give Saturn's enemy as Mars. Provenance: _doctrine/friendship.md.
_BLIND_COMBINATIONS: dict[str, frozenset[str]] = {
    "Mercury": frozenset({"Jupiter", "Moon", "Mars"}),
    "Venus":   frozenset({"Jupiter", "Sun", "Moon", "Rahu"}),
    "Saturn":  frozenset({"Sun", "Moon", "Mars"}),
    "Rahu":    frozenset({"Sun", "Moon", "Mars", "Jupiter"}),
    "Ketu":    frozenset({"Sun", "Moon", "Mars"}),
}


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
    """Blind-chart test (def 27): H10 vitiated -> all planets read like the blind.

    Two branches, BOTH built, fires if EITHER holds:
      (a) a DEBILITATED planet in H10 (via dignity);
      (b) a mutual-enemy "blind combination" conjoined in H10 -- the book's
          explicit p.208 list (`_BLIND_COMBINATIONS`), a pair firing when both
          members sit in H10.
    """
    in_h10 = sorted(p for p, h in planet_house.items() if h == 10)
    in_h10_set = set(in_h10)
    debil_in_h10 = [p for p in in_h10 if dignities.get(p) == "debilitated"]
    # Enmity branch: both members of a listed blind-combination present in H10.
    enemy_pairs = sorted({
        tuple(sorted((subject, co)))
        for subject, coplanets in _BLIND_COMBINATIONS.items()
        if subject in in_h10_set
        for co in coplanets
        if co in in_h10_set
    })
    reasons = []
    if debil_in_h10:
        reasons.append(f"debilitated planet(s) in H10: {debil_in_h10}")
    if enemy_pairs:
        reasons.append("mutual-enemy blind combination(s) in H10: "
                       + ", ".join("+".join(p) for p in enemy_pairs))
    return {"blind": bool(debil_in_h10 or enemy_pairs),
            "reason": "; ".join(reasons) if reasons
                      else "H10 not vitiated (no debilitated planet, no blind combination)",
            "planets_in_h10": in_h10,
            "debilitated_in_h10": debil_in_h10,
            "enemy_pairs_in_h10": ["+".join(p) for p in enemy_pairs],
            "enmity_branch_checked": True}
