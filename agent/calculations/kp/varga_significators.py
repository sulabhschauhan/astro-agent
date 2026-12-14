"""
agent/calculations/kp/varga_significators.py
Divisional-chart (varga) house significators -- the GENERAL capability (S188).

WHY: the KP significator engine (significator_engine.py) reads D1 only. Classical
doctrine judges a matter from its relevant DIVISIONAL chart too (the shodashvarga
scheme: D9 navamsa = marriage/spouse, D10 dasamsa = career, D7 saptamsa = children,
...). This module computes significators in ANY varga so that signal can feed the
SAME ranker significator term -- a general capability driven by a domain->varga map in
the caller, NOT a per-question feature. It adds NO new scoring weight: varga
significators are merged into the existing significator set (strongest tier per house).

METHOD (deliberately narrower than the D1 engine, and WHY): a divisional chart is a
sign-mapping with WHOLE-SIGN houses from the varga lagna -- it has no Placidus cusps
and no independent nakshatra structure. So only the two SIGN-based KP routes
generalize:
    tier 2  occupant : the varga house a planet occupies
    tier 4  owner    : the varga house(s) a planet's sign rules
The nakshatra STAR-lord routes (D1 tiers 1 & 3) are a D1 (360-degree) construct and
are intentionally NOT applied in a varga (applying a D1 nakshatra lord inside a varga
has no standard basis). Node agency (conjunction/dispositor) is also left to D1 (keep
the contested surface small, as significator_engine documents); nodes here get the
OCCUPANT route only (they own no sign). Tiers reuse the D1 ordinal meaning so the merge
is consistent.

Reuses the validated divisional engines: D9 via navamsa.compute_navamsa (its oracle
authority), every other varga via divisional.compute_varga.

Python 3.11.
"""
from __future__ import annotations

from agent.chart_calculator import SIGN_LORDS, SIGNS
from agent.calculations.vargas.divisional import compute_varga, VARGA_RULES
from agent.calculations.vargas.navamsa import compute_navamsa

_NODES = ("Rahu", "Ketu")
_TIER_OCCUPANT = 2
_TIER_OWNER = 4


def _placements(jd_ut: float, asc_lon_sidereal: float, varga: str):
    """(lagna_sign, {planet: (varga_sign, whole_sign_house)}) for any varga incl. D9."""
    if varga == "D9":
        vc = compute_navamsa(jd_ut, asc_lon_sidereal)
        return vc.d9_lagna_sign, {p: (pl.d9_sign, pl.d9_house)
                                  for p, pl in vc.placements.items()}
    vc = compute_varga(jd_ut, asc_lon_sidereal, varga)
    return vc.lagna_sign, {p: (pl.varga_sign, pl.varga_house)
                           for p, pl in vc.placements.items()}


def compute_varga_significators(jd_ut: float, asc_lon_sidereal: float,
                                varga: str) -> dict[str, dict[int, dict]]:
    """Whole-sign occupancy + ownership significators in `varga`.

    Returns {planet: {house_int: {"tier": 2|4, "via": str}}}, the strongest route
    per house (occupant tier 2 beats owner tier 4). Pure apart from the ephemeris
    calls inside the divisional engines.

    Raises:
        ValueError: unknown varga (not "D9" and not in divisional.VARGA_RULES), or
            jd_ut / asc_lon_sidereal out of range (propagated from the engines).
    """
    if varga != "D9" and varga not in VARGA_RULES:
        raise ValueError(f"unknown varga {varga!r}; known: D9 + {sorted(VARGA_RULES)}")

    lagna_sign, placements = _placements(jd_ut, asc_lon_sidereal, varga)
    lagna_idx = SIGNS.index(lagna_sign)

    # sign ruling each whole-sign house, and which planet owns it
    owner_of_house = {h: SIGN_LORDS[SIGNS[(lagna_idx + h - 1) % 12]] for h in range(1, 13)}
    owns: dict[str, list[int]] = {}
    for h, lord in owner_of_house.items():
        owns.setdefault(lord, []).append(h)

    sig: dict[str, dict[int, dict]] = {}

    def _emit(planet: str, house: int, tier: int, via: str) -> None:
        acc = sig.setdefault(planet, {})
        cur = acc.get(house)
        if cur is None or tier < cur["tier"]:        # lower tier number = stronger
            acc[house] = {"tier": tier, "via": via}

    for planet, (_vsign, house) in placements.items():
        _emit(planet, house, _TIER_OCCUPANT, "varga_occupant")     # tier 2
        if planet in _NODES:
            continue                                               # nodes own no sign
        for h in owns.get(planet, []):
            _emit(planet, h, _TIER_OWNER, "varga_owner")           # tier 4

    return {p: dict(sorted(hm.items())) for p, hm in sig.items()}
