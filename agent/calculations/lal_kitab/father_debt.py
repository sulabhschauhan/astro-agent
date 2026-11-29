"""Lal Kitab Debt-to-Father (Pitra Rin) -- full detection + dignity confirm.

Source: Goswami/Vashisth, "Lal Kitab", 1952 ed., Ch.6 "Debts", pp.136-137.
Supersedes the Stage-0 narrow "father_debt_indicator" (the Jupiter main-table
row) with the book's two-degree detection + the confirmation gate.

DETECTION (an INDICATOR fires if EITHER degree matches):
  FIRST DEGREE (Mercury at the root): a planet in H9 WITH Mercury at that
    planet's listed position (table p.136).
  SECOND DEGREE (an enemy at the root): the planet sits OUTSIDE its exempt
    houses AND a listed enemy planet sits in a listed house (table p.137).

CONFIRM (book p.137): the indicator becomes a VERDICT only if a house among
  {2,5,9,12} is in a "debilitated condition" -- read here as a DEBILITATED
  planet (per lal_kitab.dignity) in one of those houses. (H2/H5 cannot hold a
  debilitated planet in the LK table, so this is effectively H9/H12.) Without
  the confirm, the book says there is NO debt to father.

TRANSCRIPTION CAVEATS (flagged for a book-check, Validation-Source):
  - The "as evil" qualifier (2nd-degree Jupiter/Saturn rows) and "alone or more
    than one" (Venus row) are NOT fully modelled: any listed enemy in a listed
    house triggers (permissive). Refine against the book if it over-fires.
  - All cells are OCR-derived; verify the Jupiter 2nd-degree OR-block especially.

Parameters only; the MEANING of the debt is corpus doctrine. Python 3.11.
"""
from __future__ import annotations
from typing import Mapping

__all__ = ["detect_father_debt"]

# FIRST DEGREE: planet-in-H9 -> the Mercury house(s) that complete the debt.
_FIRST_DEGREE: dict[str, frozenset[int]] = {
    "Jupiter": frozenset({12}), "Sun": frozenset({5}), "Moon": frozenset({4}),
    "Venus": frozenset({2, 7}), "Mars": frozenset({1, 8}),
    "Saturn": frozenset({10, 11}), "Rahu": frozenset({12}), "Ketu": frozenset({6}),
}

# SECOND DEGREE: planet -> (exempt houses it must be OUTSIDE,
#                           [(enemy planets, houses they must sit in), ...] OR'd)
_SECOND_DEGREE: dict[str, tuple] = {
    "Jupiter": (frozenset({2, 3, 5, 6, 9, 12}),
                [(frozenset({"Saturn"}), frozenset({2})),
                 (frozenset({"Venus"}), frozenset({5})),
                 (frozenset({"Mercury"}), frozenset({9})),
                 (frozenset({"Rahu"}), frozenset({12})),
                 (frozenset({"Mercury", "Venus", "Saturn"}), frozenset({3, 4, 5, 6}))]),
    "Sun": (frozenset({1, 11}),
            [(frozenset({"Venus", "Rahu", "Ketu"}), frozenset({5}))]),
    "Moon": (frozenset({4}),
             [(frozenset({"Venus", "Mercury", "Saturn"}), frozenset({4}))]),
    "Venus": (frozenset({1, 8}),
              [(frozenset({"Sun", "Moon", "Rahu"}), frozenset({2, 7}))]),
    "Mars": (frozenset({7}),
             [(frozenset({"Mercury", "Ketu"}), frozenset({1, 8}))]),
    "Mercury": (frozenset({2, 12}),
                [(frozenset({"Moon"}), frozenset({3, 6}))]),
    "Saturn": (frozenset({3, 4}),
               [(frozenset({"Sun", "Moon", "Mars"}), frozenset({10, 11}))]),
    "Rahu": (frozenset({6}),
             [(frozenset({"Sun", "Venus", "Mars"}), frozenset({12}))]),
    "Ketu": (frozenset({2}),
             [(frozenset({"Moon", "Mars"}), frozenset({6}))]),
}

_CONFIRM_HOUSES = frozenset({2, 5, 9, 12})


def _first_degree(planet_house: Mapping[str, int]) -> list[str]:
    hits = []
    merc = planet_house.get("Mercury")
    for planet, merc_houses in _FIRST_DEGREE.items():
        if planet_house.get(planet) == 9 and merc in merc_houses:
            hits.append(f"1st-degree: {planet} in H9 + Mercury in H{merc}")
    return hits


def _second_degree(planet_house: Mapping[str, int]) -> list[str]:
    hits = []
    for planet, (exempt, conds) in _SECOND_DEGREE.items():
        h = planet_house.get(planet)
        if h is None or h in exempt:
            continue
        for enemies, houses in conds:
            present = sorted(e for e in enemies if planet_house.get(e) in houses)
            if present:
                hits.append(f"2nd-degree: {planet} outside its exempt houses + "
                            f"{', '.join(present)} in {sorted(houses)}")
                break
    return hits


def detect_father_debt(planet_house: Mapping[str, int],
                       dignities: Mapping[str, str]) -> dict:
    """Return the father-debt verdict with its trace.

    verdict: 'confirmed' | 'indicated_not_confirmed' | 'none'.
    """
    indicators = _first_degree(planet_house) + _second_degree(planet_house)
    confirm = sorted(p for p, h in planet_house.items()
                     if h in _CONFIRM_HOUSES and dignities.get(p) == "debilitated")
    if not indicators:
        verdict = "none"
    elif confirm:
        verdict = "confirmed"
    else:
        verdict = "indicated_not_confirmed"  # book: "no debt to father"
    return {"verdict": verdict, "indicators": indicators,
            "confirm_debilitated_in_2_5_9_12": confirm}
