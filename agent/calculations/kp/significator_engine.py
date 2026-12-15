"""
agent/calculations/kp/significator_engine.py
KP (Krishnamurti Paddhati) house-significator engine -- EPHEMERIS-COMPUTED,
not parsed. Distinct from significators.py (the AstroSage-PDF parser, kept as
the offline oracle). This module derives significators from the chart's own
computed primitives, so a served answer never depends on a PDF being present
(PDF-AS-ORACLE-ONLY, S143).

METHOD (K.S. Krishnamurti, KP Reader II -- Fundamentals of Astrology; node
agency: Reader IV). A planet P signifies a house by four classical routes,
in descending strength:
    tier 1  star_of_occupant : the house(s) P's STAR-LORD occupies
    tier 2  occupant         : the house(s) P occupies
    tier 3  star_of_owner    : the house(s) P's STAR-LORD owns
    tier 4  owner            : the house(s) P owns
NODE AGENCY (Rahu/Ketu only, additional to the fourfold above). A node owns no
sign, so it ACTS AS the planet(s) it represents and signifies their houses, via:
(i) its star-lord [already covered by tier 1/3], (ii) the planet(s) it is CONJOINED
with (same KP bhava), (iii) its SIGN-DISPOSITOR, and (iv) any planet ASPECTING it
(graha drishti). For (ii)-(iv) the node INHERITS the represented planet's own route
tier -- that planet's OCCUPIED house at tier 2, its OWNED houses at tier 4 -- i.e. it
scores a house exactly as the planet it stands in for would. No curated magnitude.
Source: KP Readers l.3958-4119 / K-P-Reader-2 l.2137-2161, which give the agency rule
explicitly and rank a node's representation at least as strong as the planet (l.4117,
"stronger than any planet ... first preference").

S189 CORRECTION (supersedes the earlier S145/S161 node handling): the engine formerly
(a) OMITTED aspect-agency and (b) emitted conjunction/dispositor routes at tier=None,
which the ranker floored at the WEAKEST weight -- the OPPOSITE of the doctrine. The
"tier=None because the ordering is contested" rationale was factually wrong: the S189
source trace found the ordering IS given and nodes rank first. Fixed for FIDELITY
(the engine must compute the chart faithfully to the source); measured on the AA
back-test = no significant regression, zero false-silence. The conservative INHERIT
form (not the more aggressive "first-preference tier-1") is used -- it is what was
measured.

DOMAIN-NEUTRAL BY CONSTRUCTION: this computes significations for ALL 12 houses
of every planet. It has no concept of "marriage"/"career"/"children" -- the
question's house-set (marriage->2,7,11; career->2,6,10,11; children->2,5,11)
is applied downstream by significators_for_house() + the interpreter reading
retrieved classical rules, NOT by any branch here.

AYANAMSHA (KNOWN v1 LIMITATION, flagged for review): occupancy/ownership are
read off meta['house_cusps_kp_sidereal'] (KP/Krishnamurti ayanamsha) while
planet longitudes in planetary_positions are Lahiri. The Lahiri-KP gap is
~5-6 arcmin (see sub_lords.py), immaterial to which ~30deg house a planet
falls in EXCEPT within ~one gap-width of a cusp. Such planets are flagged in
the returned 'boundary_warnings'. The clean fix -- surface ayanamsha_kp in
meta and convert planet longitudes before placing them -- is a separate
surgical edit to chart_calculator, intentionally not bundled here.

Python 3.11.
"""
from __future__ import annotations

import logging

from agent.chart_calculator import SIGN_LORDS, _nakshatra, _sign
from agent.calculations.core.aspects import does_planet_aspect_sign

logger = logging.getLogger(__name__)

_PLANETS = ("Sun", "Moon", "Mars", "Mercury", "Jupiter",
            "Venus", "Saturn", "Rahu", "Ketu")
_NODES = ("Rahu", "Ketu")

# Classical fourfold strength, lower = stronger (KP Reader II).
_TIER = {"star_of_occupant": 1, "occupant": 2, "star_of_owner": 3, "owner": 4}

# S189 node-agency route tiers (see module docstring): a node INHERITS the represented
# planet's own route tier -- that planet's OCCUPIED house -> tier 2 (occupant-equivalent),
# its OWNED houses -> tier 4 (owner-equivalent) -- so a node scores a house exactly as
# the planet it stands in for would. No curated magnitude. Covers conjunction, aspect
# (via core/aspects.does_planet_aspect_sign) and sign-dispositor agency.
_NODE_ROUTE_TIER = {
    "node_conjunction_occ": 2, "node_aspect_occ": 2, "node_dispositor_occ": 2,
    "node_conjunction_own": 4, "node_aspect_own": 4, "node_dispositor_own": 4,
}
# combined route->tier lookup used by _emit (classical fourfold + node agency).
_ROUTE_TIER = {**_TIER, **_NODE_ROUTE_TIER}

# A planet within this many degrees of a KP cusp may be placed in the wrong
# house by the Lahiri-vs-KP ayanamsha mix (see AYANAMSHA note above).
# Justification: the gap is ~5-6 arcmin (~0.10deg); 0.25deg is a ~2.5x margin
# that flags the genuinely-ambiguous cases without spamming mid-house planets.
# Scope guard: only warns; never silently reassigns. TUNING NOTE: tighten once
# ayanamsha_kp is surfaced and longitudes are converted (then this can drop to
# a pure cross-ephemeris residual, ~arcsec).
_CUSP_BOUNDARY_THRESHOLD_DEG = 0.25


def _house_of_longitude(lon: float, cusps: list[float]) -> int:
    """1-12: the KP bhava a sidereal longitude falls in, by cusp spans.
    cusps[i] = start of house i+1; a house runs from its cusp to the next."""
    lon %= 360.0
    for h in range(12):
        start, end = cusps[h], cusps[(h + 1) % 12]
        if start < end:
            if start <= lon < end:
                return h + 1
        else:  # span wraps past 360
            if lon >= start or lon < end:
                return h + 1
    # Exhaustive 12-span cover of 0-360; unreachable for finite input.
    raise ValueError(f"_house_of_longitude: {lon} matched no cusp span {cusps!r}")


def _cusp_boundary_flags(planet_lon: dict[str, float], cusps: list[float]) -> list[str]:
    warnings: list[str] = []
    for p, lon in planet_lon.items():
        lon %= 360.0
        for c in cusps:
            d = abs((lon - c + 180.0) % 360.0 - 180.0)
            if d <= _CUSP_BOUNDARY_THRESHOLD_DEG:
                warnings.append(
                    f"{p} at {lon:.4f} is {d*60:.1f}' from a KP cusp -- "
                    f"house placement is ayanamsha-boundary-sensitive"
                )
                break
    return warnings


def compute_kp_significators(chart: dict) -> dict:
    """Ephemeris-computed KP house significators for all 9 planets.

    Args:
        chart: a calculate_chart() dict. Requires chart['planetary_positions']
            (each planet with a 'longitude', Lahiri sidereal) and
            chart['meta']['house_cusps_kp_sidereal'] (12 floats, index 0 =
            house 1's KP cusp).

    Returns:
        {
          "significators": {planet: {house_int: {"tier": int|None, "via": str}}},
          "boundary_warnings": [str, ...],
        }
        For each planet, the STRONGEST route to each house is kept (a numeric
        tier always beats a node-agency None; lower numeric beats higher).

    Raises:
        KeyError/ValueError/TypeError on a malformed chart shape -- fail LOUD
        here (this is a direct calculation, mirroring sub_lords.kp_house_sub_lord);
        the fail-SOFT boundary belongs in the fact composer that wraps this.
    """
    positions = chart["planetary_positions"]
    cusps = chart["meta"]["house_cusps_kp_sidereal"]
    if not isinstance(cusps, (list, tuple)) or len(cusps) != 12:
        raise ValueError(
            f"compute_kp_significators: house_cusps_kp_sidereal must be length 12, "
            f"got {cusps!r}"
        )

    planet_lon = {p: float(positions[p]["longitude"]) % 360.0
                  for p in _PLANETS if p in positions}

    # --- primitives, all KP-cuspal (not whole-sign) ---
    house_of = {p: _house_of_longitude(lon, cusps) for p, lon in planet_lon.items()}
    occupants: dict[int, list[str]] = {h: [] for h in range(1, 13)}
    for p, h in house_of.items():
        occupants[h].append(p)
    owner = {h: SIGN_LORDS[_sign(cusps[h - 1])] for h in range(1, 13)}  # KP cuspal owner
    owns: dict[str, list[int]] = {}
    for h, lord in owner.items():
        owns.setdefault(lord, []).append(h)
    star_lord = {p: _nakshatra(lon)[2] for p, lon in planet_lon.items()}

    def _emit(acc: dict[int, dict], house: int | None, via: str) -> None:
        if house is None:
            return
        tier = _ROUTE_TIER.get(via)  # numeric for every emitted route
        cur = acc.get(house)
        if cur is None:
            acc[house] = {"tier": tier, "via": via}
        elif tier is not None and (cur["tier"] is None or tier < cur["tier"]):
            acc[house] = {"tier": tier, "via": via}

    significators: dict[str, dict[int, dict]] = {}
    for p in planet_lon:
        acc: dict[int, dict] = {}
        sl = star_lord[p]
        if sl in house_of:                       # tier 1: star-lord's occupancy
            _emit(acc, house_of[sl], "star_of_occupant")
        _emit(acc, house_of[p], "occupant")      # tier 2
        for h in owns.get(sl, []):               # tier 3: star-lord's ownership
            _emit(acc, h, "star_of_owner")
        for h in owns.get(p, []):                # tier 4: own ownership
            _emit(acc, h, "owner")
        if p in _NODES:                          # node agency (S189 -- see module docstring)
            # A node ACTS AS the planet(s) it represents, INHERITING that planet's own
            # route tier: the represented planet's OCCUPIED house -> tier 2, its OWNED
            # houses -> tier 4 (so a node scores a house exactly as the planet it stands
            # in for would -- no curated magnitude). KP Readers l.3958-4119.
            # (ii) CONJUNCTION -- planets in the same KP bhava as the node
            for c in occupants[house_of[p]]:
                if c == p:
                    continue
                _emit(acc, house_of[c], "node_conjunction_occ")
                for h in owns.get(c, []):
                    _emit(acc, h, "node_conjunction_own")
            # (iii) SIGN-DISPOSITOR
            disp = SIGN_LORDS[_sign(planet_lon[p])]
            if disp in house_of:
                _emit(acc, house_of[disp], "node_dispositor_occ")
            for h in owns.get(disp, []):
                _emit(acc, h, "node_dispositor_own")
            # (iv) ASPECT-AGENCY: a planet ASPECTING the node (graha drishti) represents
            # it just as a conjoined planet does (KP Readers l.3976/4044-4050;
            # K-P-Reader-2 l.2137+). Non-node aspectors only.
            node_sign = _sign(planet_lon[p])
            for a in planet_lon:
                if a in _NODES or a == p:
                    continue
                if does_planet_aspect_sign(a, _sign(planet_lon[a]), node_sign):
                    _emit(acc, house_of[a], "node_aspect_occ")
                    for h in owns.get(a, []):
                        _emit(acc, h, "node_aspect_own")
        significators[p] = dict(sorted(acc.items()))

    return {
        "significators": significators,
        "boundary_warnings": _cusp_boundary_flags(planet_lon, list(cusps)),
    }


def significators_for_house(table: dict, house: int) -> list[tuple[str, int | None, str]]:
    """Domain-neutral reader: which planets signify `house`, strongest first.

    Args:
        table: compute_kp_significators()['significators'].
        house: 1-12.

    Returns:
        [(planet, tier, via), ...] sorted by strength. Numeric tiers ascend
        (1 strongest); node-agency (tier=None) sorts last but is retained --
        the interpreter decides how to weigh it, this engine does not drop it.
    """
    if not (1 <= house <= 12):
        raise ValueError(f"significators_for_house: house must be 1-12, got {house}")
    rows = [(p, sig[house]["tier"], sig[house]["via"])
            for p, sig in table.items() if house in sig]
    return sorted(rows, key=lambda r: (r[1] is None, r[1] if r[1] is not None else 99))
