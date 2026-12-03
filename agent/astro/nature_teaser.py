"""Deterministic 'nature & behaviour' teaser (S178, Phase 1.1).

A FREE, PRE-LOGIN reveal: any visitor enters birth details and sees a short,
specific, non-Barnum read of their temperament BEFORE the login gate. No LLM
(so it is free to serve and abuse-safe) and fully reproducible.

HONESTY POSTURE (do not weaken):
  - This is a TEASER, not the reading. The deep, cited interpretation stays
    behind the gated Q&A. This module never claims to be that.
  - It is composed ONLY from facts the engine already computes (nakshatra +
    its lord + pada, Moon sign, Lagna + Lagna-lord placement) and the
    Muhurtha-Chinthamani-sourced GANA_BY_NAKSHATRA table -- NOT from 27
    hand-authored personality paragraphs (that would be fabricated doctrine,
    the Validation-Source failure class). The planet / sign / house phrases
    below are STANDARD significator vocabulary (the same words the corpus uses),
    stated as TENDENCIES, never as a fixed-fate verdict (QI-KIND tone).
  - Specificity defeats Barnum: every sentence is anchored to the person's own
    exact placements, not generic adjectives.

Pure function over the `calculate_chart` dict; never raises on a well-formed
chart (fields it can't resolve are simply dropped from the output).

Python 3.11.
"""
from __future__ import annotations

import logging

from agent.calculations.compatibility._ashtakoot_tables import GANA_BY_NAKSHATRA
from agent.calculations.core._panchanga_tables import NAKSHATRA_NAMES

logger = logging.getLogger(__name__)

__all__ = ["build_nature_teaser"]

# Standard graha significator vocabulary (the "inner drive" a planet lends when
# it rules the Moon's nakshatra or the Ascendant). Tendency-framed; classical.
_PLANET_NATURE: dict[str, str] = {
    "Sun": "self-expression, dignity and a need to stand for something",
    "Moon": "feeling, memory and a caring, receptive instinct",
    "Mars": "drive, courage and a competitive, get-it-done edge",
    "Mercury": "quick thinking, curiosity and a gift for communication",
    "Jupiter": "meaning, optimism and a natural teacher's instinct",
    "Venus": "warmth, beauty and a love of harmony and connection",
    "Saturn": "patience, discipline and a long, deliberate game",
    "Rahu": "ambition, hunger and an unconventional, boundary-pushing streak",
    "Ketu": "detachment, intuition and an inward, questioning search",
}

# Moon-sign emotional temperament (element + modality, standard). Tendency-framed.
_SIGN_NATURE: dict[str, str] = {
    "Aries": "restless, direct and quick to act",
    "Taurus": "steady, sensual and deeply loyal",
    "Gemini": "curious, versatile and mentally quick",
    "Cancer": "tender, protective and strongly tied to home and feeling",
    "Leo": "warm, proud and happiest with something to lead",
    "Virgo": "precise, helpful and quietly self-critical",
    "Libra": "fair-minded, relational and drawn to balance",
    "Scorpio": "intense, private and all-or-nothing",
    "Sagittarius": "optimistic, freedom-loving and candid",
    "Capricorn": "serious, ambitious and built for the long haul",
    "Aquarius": "independent, principled and a little contrarian",
    "Pisces": "imaginative, empathetic and easily moved",
}

# Gana temperament (Muhurtha-Chinthamani grouping). Tendency-framed, no value word.
_GANA_NATURE: dict[str, str] = {
    "Deva": "a refined, good-natured 'deva' temperament",
    "Manushya": "a balanced, practical 'human' temperament",
    "Rakshasa": "an intense, strong-willed 'rakshasa' temperament",
}

# House-of-life themes (standard bhava significations) for where the Lagna lord sits.
_HOUSE_THEME: dict[int, str] = {
    1: "yourself, your body and how you show up",
    2: "what you build, value and say",
    3: "effort, courage and your own hands",
    4: "home, roots and inner peace",
    5: "creativity, mind and what you love",
    6: "work, service and overcoming obstacles",
    7: "partnership and the people you pair with",
    8: "depth, change and what stays hidden",
    9: "belief, luck and the bigger picture",
    10: "career, standing and visible action",
    11: "gains, friends and your wider network",
    12: "retreat, release and the inner life",
}


def _ordinal(n: int) -> str:
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _gana_for(nakshatra_name: str):
    """nakshatra NAME -> gana string, via the sourced table; None if unresolved."""
    try:
        idx = NAKSHATRA_NAMES.index(nakshatra_name)
    except (ValueError, AttributeError):
        return None
    return GANA_BY_NAKSHATRA.get(idx)


def build_nature_teaser(chart: dict) -> dict:
    """Compose the deterministic nature teaser from a calculate_chart dict.

    Returns a view dict:
      headline      -- short identity line for the 'verdict' treatment / screenshot
      signature     -- the raw computed anchors (chips)
      nature        -- 2-4 plain-English tendency sentences
      dasha_line    -- "You're in a X-Y chapter through <date>."
      dasha         -- structured {mahadasha, antardasha} with dates
      disclaimer    -- the honest, no-fixed-fate line
    Fields that can't be resolved from the chart are omitted, never guessed.
    """
    lg = chart.get("lagna_chart") or {}
    pp = chart.get("planetary_positions") or {}
    da = chart.get("dasha") or {}

    ascendant = lg.get("ascendant")
    asc_lord = lg.get("ascendant_lord")
    moon_sign = lg.get("rasi")
    nak = lg.get("nakshatra")
    pada = lg.get("nakshatra_pada")
    nak_lord = lg.get("nakshatra_lord")
    gana = _gana_for(nak) if nak else None

    signature = {
        "ascendant": ascendant,
        "ascendant_lord": asc_lord,
        "moon_sign": moon_sign,
        "nakshatra": nak,
        "pada": pada,
        "nakshatra_lord": nak_lord,
        "gana": gana,
    }

    nature: list[str] = []
    # 1. Moon nakshatra + its lord -> inner world.
    if nak and nak_lord and nak_lord in _PLANET_NATURE:
        pada_txt = f" ({_ordinal(pada)} pada)" if pada else ""
        nature.append(
            f"Your Moon rides {nak}{pada_txt}, ruled by {nak_lord} — so your "
            f"inner world tends to run on {_PLANET_NATURE[nak_lord]}."
        )
    # 2. Gana temperament.
    if gana and gana in _GANA_NATURE:
        nature.append(
            f"That star carries {_GANA_NATURE[gana]} — how you meet people when "
            f"your guard is down."
        )
    # 3. Moon sign emotional nature.
    if moon_sign and moon_sign in _SIGN_NATURE:
        nature.append(
            f"With the Moon in {moon_sign}, you tend to feel things "
            f"{_SIGN_NATURE[moon_sign]}."
        )
    # 4. Lagna + Lagna-lord placement -> outward self.
    asc_house = None
    if asc_lord and isinstance(pp.get(asc_lord), dict):
        asc_house = pp[asc_lord].get("house")
    if ascendant and asc_lord and asc_lord in _PLANET_NATURE:
        tail = ""
        if isinstance(asc_house, int) and asc_house in _HOUSE_THEME:
            tail = (f", and its ruler {asc_lord} sits in your {_ordinal(asc_house)} "
                    f"house — so that energy pours into {_HOUSE_THEME[asc_house]}")
        nature.append(
            f"To the world you lead as {ascendant} rising{tail}."
        )

    # Dasha line (the "you are in your X chapter until <date>" hook).
    dasha: dict = {}
    dasha_line = None
    md = da.get("current_mahadasha") or {}
    ad = da.get("current_antardasha") or {}
    if md.get("lord"):
        dasha["mahadasha"] = {"lord": md.get("lord"), "start": md.get("start"),
                              "end": md.get("end")}
        if ad.get("lord"):
            dasha["antardasha"] = {"lord": ad.get("lord"), "start": ad.get("start"),
                                   "end": ad.get("end")}
            dasha_line = (f"Right now you're in a {md['lord']}–{ad['lord']} chapter"
                          + (f", running through {ad['end']}." if ad.get("end") else "."))
        else:
            dasha_line = (f"Right now you're in your {md['lord']} chapter"
                          + (f", running through {md['end']}." if md.get("end") else "."))

    headline = None
    if nak and ascendant:
        headline = f"{nak} Moon · {ascendant} rising"
    elif ascendant:
        headline = f"{ascendant} rising"

    return {
        "headline": headline,
        "signature": signature,
        "nature": nature,
        "dasha_line": dasha_line,
        "dasha": dasha,
        "disclaimer": (
            "A quick read of tendencies from your chart — not a fixed fate, and "
            "generated by AI, not a human astrologer. Ask a question for the full, "
            "sourced reading."
        ),
    }
