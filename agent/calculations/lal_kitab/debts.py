"""Lal Kitab debt (Rin) detection -- Stage 0 (deterministic, no ephemeris).

Source: Pt. Beni Madhav Goswami & Pt. Laxmi Kant Vashisth, "Lal Kitab
(Red Book of Astrology)", 1952 edition -- Chapter 6 "Debts", main debt
table (printed pp. 132-135). Formula is the book's; this module only
restates it. No oracle: Lal Kitab has no numerical oracle, so validation
is against the book's own worked examples (fidelity, not truth).

SCOPE (Stage 0): the 9-row MAIN debt table only. A debt is detected when the
named planet sits in one of its trigger houses AND one of the named "enemy"
planets is CONJUNCT (same house). Eight debts are issued as definitive
findings. The ninth, Debt to Father, additionally depends on a first/second-
degree system (pp. 136-137) that needs the Lal Kitab house-dignity layer to
CONFIRM -- Stage 0 does NOT issue a father-debt verdict; it only raises a
`father_debt_indicator` flag (deferred to Stage 1). Remedies are out of scope
by product decision. Parameters only -- the meaning/symptoms of each debt are
corpus doctrine, applied by the interpreter, not encoded here.
"""
from __future__ import annotations
from typing import Mapping

# Goswami Ch.6 main debt table. Each entry: the debt-planet's trigger houses,
# the "enemy" planet(s) that must be conjunct, the debt name, and the source
# page. `father=True` marks the row whose verdict is deferred to Stage 1.
# NOTE: the Sun (Personal Debt) enemy-set was the one `_ocr_check` case -- the
# main-table cell prints garbled ("Venus or Sun Rahu-Ketu", p.134; the stray
# "Sun" is a print artifact, the Sun cannot be its own conjunct-enemy). RESOLVED
# S201 by reading the book directly: it is {Venus, Rahu, Ketu} in H5, corroborated
# by the clean parallel Second-Degree Father table (p.136: "Venus, Rahu, Ketu in
# No.5"). Flag cleared; value unchanged (it was already correct).
_DEBT_RULES: dict[str, dict] = {
    "Jupiter": {"houses": {2, 5, 9, 12}, "enemies": {"Venus", "Mercury"},
                "debt": "Debt to Father", "page": 132, "father": True},
    "Sun":     {"houses": {5}, "enemies": {"Venus", "Rahu", "Ketu"},
                "debt": "Personal Debt", "page": 132},
    "Moon":    {"houses": {4}, "enemies": {"Ketu"},
                "debt": "Debt to Mother", "page": 133},
    "Venus":   {"houses": {2, 7}, "enemies": {"Sun", "Rahu", "Moon"},
                "debt": "Debt to Wife", "page": 133},
    "Mars":    {"houses": {1, 8}, "enemies": {"Mercury", "Ketu"},
                "debt": "Debt to Relations", "page": 133},
    "Mercury": {"houses": {3, 6}, "enemies": {"Moon"},
                "debt": "Debt to Daughter/Sister", "page": 134},
    "Saturn":  {"houses": {10, 11}, "enemies": {"Sun", "Moon", "Mars"},
                "debt": "Atrocious Debt", "page": 135},
    "Rahu":    {"houses": {12}, "enemies": {"Sun", "Venus", "Mars"},
                "debt": "Debt to the Unborn", "page": 135},
    "Ketu":    {"houses": {6}, "enemies": {"Moon"},
                "debt": "Debt to Gods/Nature", "page": 135},
}

_PLANETS = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus",
            "Saturn", "Rahu", "Ketu")


def detect_debts(planet_house: Mapping[str, int]) -> dict:
    """Detect Lal Kitab debts from a planet->house (1..12) mapping.

    Returns {"debts": [finding, ...], "father_debt_indicator": bool,
             "errors": [str, ...]}. Fail-soft: a malformed/absent placement is
    skipped and recorded in `errors`, never raised, so one bad input never
    denies the whole reading.
    """
    findings: list[dict] = []
    errors: list[str] = []
    father = False

    for planet, rule in _DEBT_RULES.items():
        try:
            house = planet_house.get(planet)
            if house is None:
                errors.append(f"{planet}: no house placement provided")
                continue
            if int(house) not in rule["houses"]:
                continue
            # "enemy posited alongwith" == conjunct in the same house.
            conjunct = sorted(
                e for e in rule["enemies"]
                if e != planet and planet_house.get(e) == house
            )
            if not conjunct:
                continue
            if rule.get("father"):
                father = True  # verdict deferred to Stage 1 (needs dignity)
                continue
            findings.append({
                "debt": rule["debt"],
                "debt_planet": planet,
                "trigger_house": house,
                "enemy_planets": conjunct,
                "source_page": rule["page"],
                "ocr_check": rule.get("_ocr_check", False),
            })
        except (TypeError, ValueError) as exc:
            errors.append(f"{planet}: {exc}")

    return {"debts": findings, "father_debt_indicator": father, "errors": errors}
