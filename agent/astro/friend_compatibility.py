"""Two-chart FRIENDSHIP compatibility -- a reduced, platonic synastry.

WHY THIS IS A SEPARATE FEATURE, NOT THE MARRIAGE SCORE RELABELLED (S175).
The 36-point Ashtakoot (Guna Milan) is marriage-specific by construction:
Yoni (sexual, 4 pts) and Nadi (progeny/genetic, 8 pts) together are a THIRD
of the score and are irrelevant -- actively misleading -- between two friends
(surfacing "Nadi dosha" to two friends is nonsense). There is NO classical
"friendship Guna Milan" and therefore NO oracle that grades a friendship
TOTAL. So this module deliberately:

  * computes ONLY the friendship-relevant kootas, never Yoni/Nadi (they are
    not even calculated here, so nothing can leak them);
  * emits the individually oracle-validated PER-KOOTA outputs as PARAMETERS
    (each koota score is itself gradeable against AstroSage -- see
    tests/calculations/compatibility/), plus Western-corroborated 3rd/11th
    house overlays;
  * NEVER sums them into a single "friendship score out of N". A composite
    number here would be a fabricated coefficient with no oracle to validate
    it -- the exact pattern the project's LONGEVITY lock forbids (parameters
    from calcs, importance from doctrine, never an invented number). The
    output carries a QUALITATIVE read built by restating each koota's own
    classical meaning; there is no `score`/`total`/`out_of` key anywhere.

CORE vs SECONDARY (sourced, not guessed).
  * CORE -- Graha Maitri (mental/intellectual rapport, the two Moon-sign
    lords' natural friendship) and Gana (temperament: Deva/Manushya/
    Rakshasa). These are the two kootas classical + modern sources agree
    bear directly on friendship.
  * SECONDARY -- Tara (mutual well-being/luck; its friendship relevance is
    contested across sources, so it is shown as a softer signal) and the
    Bhakoot 6/8 (Shadashtaka) FRICTION axis ONLY. Bhakoot's 2/12 and 5/9
    results are marriage-prosperity / progeny framed and are deliberately
    NOT surfaced for friendship (honest silence).

HOUSE OVERLAYS (two-chart, whole-sign). A friend's Moon/Mercury/Sun/Jupiter
landing in your 11th (friends, gains, shared aspirations) or 3rd (peers,
daily contact, communication) is the classical + Western friendship signal.
These depend on the ASCENDANT, so they are reliable only when BOTH birth
times are confident; otherwise they are withheld as unreliable, not faked.

This module touches neither the Q&A pipeline nor Path A; it reuses the
locked koota calculators and the ephemeris helper as pure functions.
"""
from __future__ import annotations

import logging

import swisseph as swe  # attribute-style access is a hard project constraint

from agent.calculations.compatibility.koota_types import KootaNatalInfo
from agent.calculations.compatibility.sign_lord import compute_graha_maitri_koota
from agent.calculations.compatibility.sign_lord import compute_bhakoot_koota
from agent.calculations.compatibility.trivial import (
    compute_gana_koota,
    compute_tara_koota,
)
from agent.calculations.helpers import ephemeris
from agent.chart_calculator import SIGNS, NAKSHATRAS

logger = logging.getLogger(__name__)

__all__ = [
    "build_friend_compatibility",
    "render_friend_compatibility",
    "FRIENDSHIP_PLANETS",
]

# The planets whose inter-chart house placement carries a friendship reading
# (Moon = emotional support, Mercury = communication, Sun = shared purpose,
# Jupiter = growth/mentorship). Venus/Mars are deliberately excluded -- their
# synastry meaning is romantic, not platonic.
FRIENDSHIP_PLANETS = ("Moon", "Mercury", "Sun", "Jupiter")

# Whole-sign houses that read as friendship-positive when a partner's planet
# falls in them, with the classical theme each carries.
_OVERLAY_HOUSES = {
    11: "friends, gains and shared aspirations",
    3: "peers, daily contact and communication",
}

_SCHEMA = "friend_compatibility/v1"


def _koota_natal_info_from_chart(chart: dict) -> KootaNatalInfo:
    """Bridge calculate_chart() output -> KootaNatalInfo.

    Mirrors agent.infra.chart_profile._koota_natal_info_from_chart exactly
    (a parity test pins the two together). Replicated here rather than
    imported so the friendship feature stays independent of the Path A
    profile module. moon_sign/nakshatra come from lagna_chart (whose `rasi`
    field IS the Moon sign -- see chart_calculator.calculate_chart); the
    Moon longitude is recomputed via the sidereal-Lahiri ephemeris helper
    because calculate_chart()'s public output does not expose it.
    """
    lagna = chart["lagna_chart"]
    moon_sign = SIGNS.index(lagna["rasi"])
    nakshatra = NAKSHATRAS.index(lagna["nakshatra"])
    moon_longitude = ephemeris.sidereal_longitude(chart["meta"]["jd_ut"], swe.MOON)
    return KootaNatalInfo(
        moon_sign=moon_sign, moon_longitude=moon_longitude, nakshatra=nakshatra
    )


def _person_summary(chart: dict, time_confident: bool) -> dict:
    bd = chart.get("birth_details") or {}
    lagna = chart["lagna_chart"]
    return {
        "name": bd.get("name"),
        "moon_sign": lagna["rasi"],
        "nakshatra": lagna["nakshatra"],
        "ascendant": lagna["ascendant"],
        "time_confident": bool(time_confident),
    }


def _graha_maitri_signal(a: KootaNatalInfo, b: KootaNatalInfo) -> dict:
    """Restate Graha Maitri as a mental-rapport reading from the Moon-sign
    lords' classical relation (NOT from a re-thresholded number)."""
    k = compute_graha_maitri_koota(a, b)
    d = k.details
    if d.get("shortcut") == "same_lord":
        valence, meaning = "strong", (
            "You share the same Moon-sign ruler -- a natural, easy meeting of minds."
        )
    else:
        rels = (d["boy_relation_to_girl_lord"], d["girl_relation_to_boy_lord"])
        friends = rels.count("Friend")
        enemies = rels.count("Enemy")
        if friends == 2:
            valence, meaning = "strong", "Strong mental and intellectual rapport."
        elif enemies == 0:
            valence, meaning = "good", "Comfortable, generally easy understanding."
        elif friends >= 1:
            valence, meaning = "mixed", (
                "Rapport in one direction, friction in the other -- you may \"get\" "
                "each other unevenly."
            )
        else:
            valence, meaning = "friction", (
                "Different mental wiring; understanding each other takes effort."
            )
    return {
        "koota": "GrahaMaitri",
        "label": "Mental rapport",
        "tier": "core",
        "tradition": "vedic",
        "valence": valence,
        "meaning": meaning,
        "lords": (d["boy_moon_sign_lord"], d["girl_moon_sign_lord"]),
    }


def _score_tier_valence(score: float, max_score: int) -> str:
    """Restate a single oracle-gradeable koota score as a qualitative tier.

    This maps ONE koota's own score (which AstroSage itself reports per
    koota -- so it is oracle-backed, not invented) to plain language. It is
    NOT a composite: no koota is ever summed with another here.
    """
    frac = score / max_score if max_score else 0.0
    if frac >= 0.99:
        return "strong"
    if frac >= 0.5:
        return "good"
    if frac > 0.0:
        return "mixed"
    return "friction"


def _gana_signal(a: KootaNatalInfo, b: KootaNatalInfo) -> dict:
    k = compute_gana_koota(a, b)
    valence = _score_tier_valence(k.score, k.max_score)
    ganas = (k.details["boy_gana"], k.details["girl_gana"])
    meaning = {
        "strong": "Harmonious temperaments -- you are wired to get along.",
        "good": "Compatible temperaments with minor differences.",
        "mixed": "Workable, but your instincts and pace can differ.",
        "friction": "A real temperament clash -- patience will be needed.",
    }[valence]
    return {
        "koota": "Gana",
        "label": "Temperament",
        "tier": "core",
        "tradition": "vedic",
        "valence": valence,
        "meaning": meaning,
        "ganas": ganas,
    }


def _tara_signal(a: KootaNatalInfo, b: KootaNatalInfo) -> dict:
    k = compute_tara_koota(a, b)
    valence = _score_tier_valence(k.score, k.max_score)
    meaning = {
        "strong": "Your birth-stars support each other's well-being and luck.",
        "good": "Generally supportive birth-star placement.",
        "mixed": "Mixed birth-star support -- fine, but not a standout.",
        "friction": "Birth-stars are not especially supportive of each other.",
    }[valence]
    return {
        "koota": "Tara",
        "label": "Mutual well-being",
        "tier": "secondary",
        "tradition": "vedic",
        "valence": valence,
        "meaning": meaning,
        "note": (
            "Tara's friendship relevance is contested across sources, so it is "
            "shown as a softer signal."
        ),
    }


def _bhakoot_friction_signal(a: KootaNatalInfo, b: KootaNatalInfo) -> dict | None:
    """Surface ONLY the 6/8 (Shadashtaka) friction axis. Bhakoot's 2/12 and
    5/9 results are marriage/progeny-framed and are withheld for friendship.
    Returns None when there is nothing friendship-relevant to say."""
    k = compute_bhakoot_koota(a, b)
    d = k.details
    dosha_type = d.get("dosha_type")
    if dosha_type == (6, 8) and k.score == 0 and d.get("cancellation") is None:
        return {
            "koota": "Bhakoot",
            "label": "Emotional friction (6/8 axis)",
            "tier": "secondary",
            "tradition": "vedic",
            "valence": "friction",
            "meaning": (
                "Your Moon signs sit on the 6/8 axis -- a known friction pattern; "
                "small misunderstandings can snowball if unaddressed."
            ),
        }
    return None


def _sign_index(sign_name: str) -> int:
    return SIGNS.index(sign_name)


def _house_of_in(planet_sign: str, asc_sign: str) -> int:
    """Whole-sign house of `planet_sign` counted from `asc_sign` (1..12).
    Matches chart_calculator._whole_sign_house (sign-index arithmetic)."""
    return (_sign_index(planet_sign) - _sign_index(asc_sign)) % 12 + 1


def _overlays_one_way(src_chart: dict, dst_chart: dict,
                      src_key: str, dst_key: str) -> list[dict]:
    """Friendship-positive overlays: src's friendship planets landing in dst's
    3rd/11th whole-sign houses."""
    out: list[dict] = []
    dst_asc = dst_chart["lagna_chart"]["ascendant"]
    pp = src_chart.get("planetary_positions") or {}
    for planet in FRIENDSHIP_PLANETS:
        info = pp.get(planet)
        if not info:
            continue
        house = _house_of_in(info["sign"], dst_asc)
        if house in _OVERLAY_HOUSES:
            out.append({
                "from": src_key,
                "to": dst_key,
                "planet": planet,
                "house": house,
                "theme": _OVERLAY_HOUSES[house],
            })
    return out


def build_friend_compatibility(
    chart_a: dict, chart_b: dict, *,
    a_time_confident: bool = True, b_time_confident: bool = True,
) -> dict:
    """Deterministic friendship-compatibility PARAMETERS for two charts.

    Never raises on an interpretive edge; raises only if a chart is
    structurally unusable (missing lagna_chart/meta), which the service
    layer turns into an honest error. Emits NO composite score.
    """
    a = _koota_natal_info_from_chart(chart_a)
    b = _koota_natal_info_from_chart(chart_b)

    core = [_graha_maitri_signal(a, b), _gana_signal(a, b)]
    secondary = [_tara_signal(a, b)]
    friction = _bhakoot_friction_signal(a, b)
    if friction is not None:
        secondary.append(friction)

    overlays_reliable = bool(a_time_confident and b_time_confident)
    overlay_signals: list[dict] = []
    if overlays_reliable:
        overlay_signals = (
            _overlays_one_way(chart_a, chart_b, "a", "b")
            + _overlays_one_way(chart_b, chart_a, "b", "a")
        )

    return {
        "schema": _SCHEMA,
        "people": {
            "a": _person_summary(chart_a, a_time_confident),
            "b": _person_summary(chart_b, b_time_confident),
        },
        "core_signals": core,
        "secondary_signals": secondary,
        "overlays": {
            "reliable": overlays_reliable,
            "signals": overlay_signals,
            "note": (
                "Overlays use the ascendant, which needs a confident birth time "
                "for both people."
                if overlays_reliable else
                "House overlays were withheld: they depend on the ascendant, which "
                "needs a confident birth time for both people."
            ),
        },
        "disclaimer": (
            "A constructed friendship reading -- there is no classical 36-point "
            "friendship match, so this is a reduced, platonic synastry computed "
            "from your charts, offered for reflection rather than as fact."
        ),
    }


# --- Presentation (reads only the parameters above; emits no number) --------

_VALENCE_RANK = {"strong": 3, "good": 2, "mixed": 1, "friction": 0}
_VALENCE_WORD = {
    "strong": "easy and warm",
    "good": "comfortable",
    "mixed": "mixed",
    "friction": "effortful",
}


def _headline(core: list[dict]) -> str:
    """A qualitative headline built ONLY from the two core signals. Never a
    score; explicitly scoped to what it is based on."""
    gm = next((s for s in core if s["koota"] == "GrahaMaitri"), None)
    gana = next((s for s in core if s["koota"] == "Gana"), None)
    gm_w = _VALENCE_WORD.get(gm["valence"], "mixed") if gm else "mixed"
    gana_w = _VALENCE_WORD.get(gana["valence"], "mixed") if gana else "mixed"
    return (
        f"On mental rapport this friendship reads {gm_w}, and on temperament "
        f"{gana_w}."
    )


def _one_line(core: list[dict], overlays: list[dict]) -> str:
    worst = min((s["valence"] for s in core), key=lambda v: _VALENCE_RANK[v])
    has_11 = any(o["house"] == 11 for o in overlays)
    if worst == "strong":
        base = "A natural, easy friendship."
    elif worst == "good":
        base = "A solid, comfortable friendship."
    elif worst == "mixed":
        base = "A friendship with real warmth and a few rough edges."
    else:
        base = "A friendship worth it, but one that asks for patience."
    if has_11:
        base += " You genuinely land in each other's circle."
    return base


def render_friend_compatibility(facts: dict) -> dict:
    """Turn PARAMETERS into a qualitative, number-free read for display."""
    core = facts.get("core_signals") or []
    secondary = facts.get("secondary_signals") or []
    overlays = (facts.get("overlays") or {}).get("signals") or []

    caveats: list[str] = []
    if not (facts.get("overlays") or {}).get("reliable", False):
        caveats.append(
            "Birth time was uncertain for at least one of you, so the "
            "house-overlay signals (shared circles, daily rapport) are left out."
        )
    frictions = [s for s in core + secondary if s["valence"] == "friction"]
    if frictions:
        caveats.append(
            "Friction on a signal is not a verdict -- real friendships hold both "
            "ease and effort."
        )

    return {
        "headline": _headline(core),
        "one_line": _one_line(core, overlays),
        "core_signals": core,
        "secondary_signals": secondary,
        "overlay_signals": overlays,
        "caveats": caveats,
        "disclaimer": facts.get("disclaimer", ""),
        "people": facts.get("people", {}),
    }
