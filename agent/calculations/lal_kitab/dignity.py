"""Lal Kitab house-based dignity -- Stage 1 keystone (deterministic, no ephemeris).

Source: Goswami/Vashisth, "Lal Kitab (Red Book of Astrology)", 1952 ed. --
Ch.3/Ch.4 "Fixed Houses" (p.~105). Lal Kitab judges a planet by the HOUSE NUMBER
it occupies, IGNORING the sign. Core rule (book p.~105 (f)): a planet exalted in
house H is debilitated in the 7th from it (H+6). Four houses carry no dignity:
H5, H11 (neither), H2 (no debilitation), H8 (no exaltation -- but debilitation is
allowed there, e.g. Moon). The exalt/debil houses below already respect those.

The per-planet exalt house is the book's; Mars (book silent in the read sections)
was triangulated against AstroSage + astrobix Lal Kitab tables (Mars exalt H10,
debil H4) -- NOT guessed. Nodes carry two exalt houses each (Rahu moves in
Mercury's 3/6, Ketu in Jupiter's 9/12; book Ch.4 Rahu/Ketu passage).

Deterministic rule arithmetic -- Lal Kitab has no numerical oracle; validate
against the book's own Fixed-House worked examples (fidelity, not truth).
Parameters only: the dignity label is a structural fact; its MEANING is corpus
doctrine, applied by the interpreter. Python 3.11.
"""
from __future__ import annotations
from typing import Mapping

# Per-planet exaltation house(s). Debilitation is the 7th from each (asserted
# below). Classical seven confirmed book+web; nodes carry two each.
_EXALT: dict[str, frozenset[int]] = {
    "Sun": frozenset({1}),
    "Moon": frozenset({2}),
    "Mars": frozenset({10}),
    "Mercury": frozenset({6}),
    "Jupiter": frozenset({4}),
    "Venus": frozenset({12}),
    "Saturn": frozenset({7}),
    "Rahu": frozenset({3, 6}),
    "Ketu": frozenset({9, 12}),
}


def _seventh_from(h: int) -> int:
    """House 7th from h in a 1..12 cycle (the LK exalt->debil map)."""
    return (h + 5) % 12 + 1


# Debilitation = 7th from each exaltation house (the book's own rule).
_DEBIL: dict[str, frozenset[int]] = {
    p: frozenset(_seventh_from(h) for h in hs) for p, hs in _EXALT.items()
}

# Cross-check the derived debilitations against the book's explicit statements,
# so a future edit to _EXALT can't silently desync the two.
_DEBIL_BOOK = {
    "Sun": {7}, "Moon": {8}, "Mars": {4}, "Mercury": {12}, "Jupiter": {10},
    "Venus": {6}, "Saturn": {1}, "Rahu": {9, 12}, "Ketu": {3, 6},
}
assert {p: set(v) for p, v in _DEBIL.items()} == _DEBIL_BOOK, "debil desync"

# Houses that carry NO dignity (informational: the table already avoids landing
# an exaltation on 5/8/11 or a debilitation on 2/5/11).
NO_DIGNITY_NOTE = {2: "no debilitation", 5: "none", 8: "no exaltation", 11: "none"}

_PLANETS = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus",
            "Saturn", "Rahu", "Ketu")


def house_dignity(planet: str, house: int) -> str:
    """'exalted' | 'debilitated' | 'neutral' for `planet` in LK `house` (1..12)."""
    if house in _EXALT.get(planet, frozenset()):
        return "exalted"
    if house in _DEBIL.get(planet, frozenset()):
        return "debilitated"
    return "neutral"


def chart_dignities(planet_house: Mapping[str, int]) -> dict:
    """Map each placed planet to its Lal Kitab house-dignity. Fail-soft: a bad
    placement is skipped into `errors`, never raised."""
    out: dict[str, str] = {}
    errors: list[str] = []
    for planet in _PLANETS:
        h = planet_house.get(planet)
        if h is None:
            errors.append(f"{planet}: no house placement provided")
            continue
        try:
            out[planet] = house_dignity(planet, int(h))
        except (TypeError, ValueError) as exc:
            errors.append(f"{planet}: {exc}")
    return {"dignities": out, "errors": errors}
