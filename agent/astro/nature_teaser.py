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

__all__ = ["build_nature_teaser", "build_fact_bundle", "llm_reading",
           "parse_reading_sections", "split_hook", "inject_name", "NATURE_MODEL"]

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

# Short, plain temperament streak for the layman glosses -- the SAME doctrine as
# _GANA_NATURE but WITHOUT the raw Sanskrit label, which reads as an insult out of
# context ("rakshasa" = demon). The Sanskrit term stays in the technical panel only.
_GANA_SHORT: dict[str, str] = {
    "Deva": "a gentle, good-natured streak",
    "Manushya": "a balanced, down-to-earth streak",
    "Rakshasa": "a determined, strong-willed streak",
}

# HONEST two-sided temperament for the LLM translator (S196). The gana's real
# classical character INCLUDING its sharper edge, in plain non-insulting words
# (never the raw "rakshasa"/"demon" label). Standard Gana doctrine -- the same
# grouping Guna-Milan uses. Fed to the model (in place of the bare Sanskrit token)
# so the temperament is translated FAITHFULLY -- otherwise the model softens an
# unexplained token and the intensity/temper edge never surfaces (the "no anger
# aspect" gap). Framed as a tendency + its flip-side, so it stays non-alarmist.
_GANA_HONEST: dict[str, str] = {
    "Deva": ("a gentle, principled, peace-seeking temperament -- kind and generous; "
             "the flip-side is you can over-accommodate and shy away from conflict"),
    "Manushya": ("a balanced, practical, ambitious temperament -- sociable and capable; "
                 "the flip-side is self-interest or inconsistency can creep in"),
    "Rakshasa": ("a forceful, strong-willed, independent temperament -- courageous and "
                 "intensely committed to what you believe; the flip-side is a sharp, "
                 "quick temper when you feel crossed or controlled, a stubborn streak, "
                 "and not letting a slight go easily"),
}

# ---- Distinctive, chart-UNIQUE hooks (S196 three-lever reveal) --------------
# These are what make a read feel "mine, not generic". Each is standard classical
# doctrine (the 5 Pancha-Mahapurusha archetypes; the Jaimini Atmakaraka drive; the
# Guna-Milan yoni animal), glossed in plain non-insulting words.
_YONI_EN: dict[str, str] = {
    "Ashwa": "horse", "Gaja": "elephant", "Mesha": "ram", "Sarpa": "serpent",
    "Shwana": "dog", "Marjara": "cat", "Mushaka": "rat", "Gow": "cow",
    "Mahisha": "buffalo", "Vyaghra": "tiger", "Mriga": "deer", "Vanara": "monkey",
    "Nakula": "mongoose", "Simha": "lion",
}
# Pancha-Mahapurusha: a planet in own/exalted sign in a kendra -> a pronounced,
# defining personality archetype. Keyed by the detector's yoga_name.
_MAHAPURUSHA_GLOSS: dict[str, str] = {
    "Ruchaka": "a bold, commanding, warrior-like drive -- action-first and strong-willed",
    "Bhadra": "a sharp, articulate, quick-learning mind -- clever and persuasive",
    "Hamsa": "a wise, principled, teacherly nature -- optimistic and widely respected",
    "Malavya": "a refined, charming, grace-loving nature -- drawn to beauty and comfort",
    "Shasha": "a disciplined, enduring nature that earns authority through perseverance -- serious and self-controlled",
}
# Jaimini Atmakaraka: the planet highest in its sign = the soul's deepest drive.
_AK_DRIVE: dict[str, str] = {
    "Sun": "to be recognised and to lead with integrity",
    "Moon": "to nurture, belong, and feel deeply connected",
    "Mars": "to act with courage and master every challenge",
    "Mercury": "to learn, communicate, and make sense of things",
    "Jupiter": "to find meaning, wisdom, and room to grow",
    "Venus": "to love, create harmony, and surround yourself with beauty",
    "Saturn": "to serve, endure, and master hard responsibility",
    "Rahu": "to break convention and reach beyond the ordinary",
}


def _deep_signals(chart: dict) -> dict:
    """Distinctive chart-UNIQUE hooks: the instinctive yoni, any Pancha-Mahapurusha
    archetype present, and the Jaimini Atmakaraka (soul's core drive). Computed from
    the chart; EACH signal is fail-open so one bad lookup never blocks the others or
    the reveal. Returns only the keys that resolved."""
    pp = chart.get("planetary_positions") or {}
    lg = chart.get("lagna_chart") or {}
    out: dict = {}
    try:  # yoni (instinctive/gut style), via the Moon's nakshatra
        from agent.calculations.compatibility._ashtakoot_tables import YONI_BY_NAKSHATRA
        nak = lg.get("nakshatra")
        if nak and nak in NAKSHATRA_NAMES:
            out["instinctive_style_animal"] = _YONI_EN.get(
                YONI_BY_NAKSHATRA.get(NAKSHATRA_NAMES.index(nak)))
    except Exception:  # noqa: BLE001
        logger.warning("deep_signals yoni failed", exc_info=True)
    try:  # Pancha-Mahapurusha archetype(s) present (0-5)
        from agent.calculations.yogas.catalog.pancha_mahapurusha import (
            PlanetPlacement, detect_pancha_mahapurusha)
        pls = [PlanetPlacement(planet=p, sign=pp[p]["sign"],
                               degree_in_sign=pp[p]["longitude"] % 30,
                               house_from_lagna=pp[p]["house"])
               for p in ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
               if isinstance(pp.get(p), dict) and pp[p].get("longitude") is not None]
        arche = [_MAHAPURUSHA_GLOSS[m.yoga_name]
                 for m in detect_pancha_mahapurusha(pls)
                 if m.yoga_name in _MAHAPURUSHA_GLOSS]
        if arche:
            out["standout_archetype"] = arche
    except Exception:  # noqa: BLE001
        logger.warning("deep_signals mahapurusha failed", exc_info=True)
    try:  # Atmakaraka (soul's core drive)
        from agent.calculations.jaimini.karakas import compute_chara_karakas
        lons = {p: pp[p]["longitude"] for p in
                ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu")
                if isinstance(pp.get(p), dict) and pp[p].get("longitude") is not None}
        if len(lons) == 8:
            ak = dict(compute_chara_karakas(lons).karakas).get("AK")
            if ak in _AK_DRIVE:
                out["soul_core_drive"] = _AK_DRIVE[ak]
    except Exception:  # noqa: BLE001
        logger.warning("deep_signals atmakaraka failed", exc_info=True)
    return out

# Short plain descriptor per graha, for one-line glosses (e.g. what a nakshatra
# tends toward, via its ruling planet). Standard significator adjectives, same
# vocabulary class as _PLANET_NATURE -- a condensed form, not new doctrine.
_PLANET_SHORT: dict[str, str] = {
    "Sun": "purposeful and proud",
    "Moon": "caring and intuitive",
    "Mars": "driven and bold",
    "Mercury": "quick-minded and expressive",
    "Jupiter": "purposeful and growth-seeking",
    "Venus": "warm and harmony-loving",
    "Saturn": "patient and disciplined",
    "Rahu": "ambitious and unconventional",
    "Ketu": "introspective and detached",
}

# What each graha governs in you (plain, for the per-placement sections).
_PLANET_DOMAIN: dict[str, str] = {
    "Sun": "your core self and sense of purpose",
    "Moon": "your feelings and instincts",
    "Mars": "your drive and how you assert yourself",
    "Mercury": "how you think and communicate",
    "Jupiter": "your sense of meaning and where you grow",
    "Venus": "how you love and what you find beautiful",
    "Saturn": "your discipline and where you carry weight",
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


def _placement_section(title: str, planet: str, pp: dict) -> dict | None:
    """A life-area section composed from where a graha ACTUALLY sits (not a
    generic sign template) -- every line anchored to the person's own chart."""
    pl = pp.get(planet)
    if not isinstance(pl, dict):
        return None
    house = pl.get("house")
    domain = _PLANET_DOMAIN.get(planet)
    if not isinstance(house, int) or house not in _HOUSE_THEME or not domain:
        return None
    return {"title": title,
            "body": (f"Your {planet} — {domain} — sits in your {_ordinal(house)} "
                     f"house, so it tends to play out through {_HOUSE_THEME[house]}.")}


def build_nature_teaser(chart: dict) -> dict:
    """Compose the deterministic nature teaser from a calculate_chart dict.

    Returns a view dict:
      headline      -- short identity line for the 'verdict' treatment / screenshot
      signature     -- the raw computed anchors (chips)
      sections      -- titled plain-English sections [{title, body}] (the reading)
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

    # ---- SECTIONS: the plain-language reading, AstroSage-style multi-section ----
    # Each section is a titled paragraph composed from the person's OWN placements.
    # The chart jargon (nakshatra/lagna/gana) lives in `signature`, NOT here, so the
    # UI can keep the layman reading and the technical panel separate.
    name = (chart.get("birth_details") or {}).get("name") or ""
    lead = f"{name.split()[0]}, " if name.strip() else ""  # first name, AstroSage-style

    sections: list[dict] = []

    # 1. Character / emotional core (Moon nakshatra + lord + gana + sign).
    char: list[str] = []
    if nak and nak_lord and nak_lord in _PLANET_NATURE:
        pada_txt = f" ({_ordinal(pada)} pada)" if pada else ""
        char.append(f"Your Moon rides {nak}{pada_txt}, ruled by {nak_lord}, so your "
                    f"inner world tends to run on {_PLANET_NATURE[nak_lord]}.")
    if gana and gana in _GANA_NATURE:
        char.append(f"The star carries {_GANA_NATURE[gana]} — how you meet people "
                    f"once your guard is down.")
    if moon_sign and moon_sign in _SIGN_NATURE:
        char.append(f"With the Moon in {moon_sign}, you tend to feel things "
                    f"{_SIGN_NATURE[moon_sign]}.")
    if char:
        sections.append({"title": "Character", "body": lead + " ".join(char)})

    # 2. How you come across (Lagna + Lagna-lord placement).
    asc_house = pp[asc_lord].get("house") if isinstance(pp.get(asc_lord), dict) else None
    if ascendant and asc_lord and asc_lord in _PLANET_NATURE:
        body = f"To the world you lead as {ascendant} rising."
        if isinstance(asc_house, int) and asc_house in _HOUSE_THEME:
            body += (f" Its ruler {asc_lord} sits in your {_ordinal(asc_house)} house, "
                     f"so {_PLANET_NATURE[asc_lord]} shapes how you show up — most "
                     f"around {_HOUSE_THEME[asc_house]}.")
        sections.append({"title": "How you come across", "body": body})

    # 3-6. Life-area sections from the REAL placements of the key grahas.
    for title, planet in (("Your mind", "Mercury"), ("Drive & energy", "Mars"),
                          ("Love & connection", "Venus"), ("Purpose & direction", "Sun")):
        sec = _placement_section(title, planet, pp)
        if sec:
            sections.append(sec)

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
    if dasha_line:
        sections.append({"title": "Right now",
                         "body": (dasha_line + " This is the chapter of life you're "
                                  "moving through — it colours the themes above, and "
                                  "shifts as the years turn.")})

    headline = None
    if nak and ascendant:
        headline = f"{nak} Moon · {ascendant} rising"
    elif ascendant:
        headline = f"{ascendant} rising"

    # ---- Layman glosses: translate each jargon anchor into a plain meaning, so
    # the ident card explains itself to someone who's never heard of a nakshatra.
    # Every gloss is drawn from the sourced vocabulary above, never invented.
    moon_gloss = _PLANET_SHORT.get(nak_lord) if nak_lord else None
    rising_gloss = _SIGN_NATURE.get(ascendant) if ascendant else None
    temperament_gloss = _GANA_SHORT.get(gana) if gana else None

    anchors: list[dict] = []
    if nak and moon_gloss:
        anchors.append({"term": f"{nak} Moon", "meaning": moon_gloss})
    if ascendant and rising_gloss:
        anchors.append({"term": f"{ascendant} rising", "meaning": rising_gloss})
    if temperament_gloss:
        anchors.append({"term": "Temperament", "meaning": temperament_gloss})

    # Receipts: distinctive, chart-specific chips so the read visibly comes from
    # THIS chart, not a generic template (S196 lever 3). Each renders in the existing
    # anchors list -- no frontend change. All fail-open.
    deep = _deep_signals(chart)
    if deep.get("standout_archetype"):
        anchors.append({"term": "A defining strength",
                        "meaning": deep["standout_archetype"][0]})
    if deep.get("soul_core_drive"):
        anchors.append({"term": "Deep drive", "meaning": deep["soul_core_drive"]})
    try:
        from agent.astro.shadbala_facts import build_shadbala_facts
        strongest = (build_shadbala_facts(chart) or {}).get("strongest")
        if strongest and strongest in _PLANET_SHORT:
            anchors.append({"term": "Strongest force",
                            "meaning": _PLANET_SHORT[strongest]})
    except Exception:  # noqa: BLE001 -- a bonus chip, never a blocker
        logger.warning("nature anchors strength failed", exc_info=True)

    # One plain sentence a layman gets at a glance: inner feel + outward manner
    # + temperament. Pieces drop out cleanly if a part can't be resolved.
    moon_feel = _SIGN_NATURE.get(moon_sign) if moon_sign else None
    summary = None
    if moon_feel and rising_gloss:
        summary = f"{moon_feel[:1].upper()}{moon_feel[1:]} by instinct, {rising_gloss} to the world"
        summary += f" — with {temperament_gloss}." if temperament_gloss else "."
    elif moon_feel:
        summary = f"{moon_feel[:1].upper()}{moon_feel[1:]} by instinct."
    elif rising_gloss:
        summary = f"{rising_gloss[:1].upper()}{rising_gloss[1:]} in how you meet the world."

    # One-line meaning of the nakshatra for the share card (via its ruling graha).
    nakshatra_gloss = (f"Guided by {nak_lord} — {moon_gloss}."
                       if nak and nak_lord and moon_gloss else None)

    return {
        "headline": headline,
        "summary": summary,
        "anchors": anchors,
        "nakshatra_gloss": nakshatra_gloss,
        "signature": signature,
        "sections": sections,
        "dasha_line": dasha_line,
        "dasha": dasha,
        "disclaimer": (
            "A quick read of tendencies from your chart — not a fixed fate, and "
            "generated by AI, not a human astrologer. Ask a question for the full, "
            "sourced reading."
        ),
    }


# ---- LLM plain-English translation of the SAME facts (S180) ----------------
NATURE_MODEL = "gpt-6-luna"

NATURE_SYSTEM = """You write a short, vivid, HONEST personality reading in plain everyday English for someone with NO knowledge of astrology. Write like a perceptive friend who sees them clearly and tells them the truth kindly — warm and specific, but even-handed, never flattering or clinical.
HARD RULES:
1. NEVER use astrology jargon. No planets, houses, signs, star names, phases, Sanskrit, or chart mechanics — the reader must never meet a word they'd have to look up.
2. Translate each supplied trait into its plain human meaning AND show it in a CONCRETE everyday moment — a brief scene of how it actually looks (at work, with friends, under stress, in a disagreement), not just a label. WEAVE related traits into flowing prose — never list.
3. Second person, warm and direct. These are tendencies, not fixed fate, and you make NO event predictions — but write with gentle conviction. Do NOT hedge every sentence; use 'may/tend to' sparingly (once or twice total).
4. Ground every sentence in the supplied traits; invent nothing. ANTI-GENERIC (critical — a generic read is the main failure): every sentence must FAIL the "this could be said of almost anyone" test. If a line would fit half of people, cut it or make it specific to this chart's actual placements and their real behavioural consequence. Prefer a few precise, almost-uncanny, specific observations over many safe, flattering generalities.
5. Culturally neutral and universal — any background or faith.
6. BALANCED, NOT FLATTERING (this is the point of the reading): show the WHOLE person — real strengths AND real growth-edges/blind spots, in roughly even measure, woven naturally through the sections (bring at least one honest soft spot into Character and one into Love & relationships, and let others surface where the traits warrant). A soft spot must be a GENUINE flip-side of a supplied trait (e.g. independence can read as distance; strong drive can tip into impatience; a need for harmony can mean your own needs go unsaid), named in plain, kind, matter-of-fact words. Never flattery-only; never alarmist, shaming, fatalistic, or a prediction of misfortune. Honesty here reads as being truly seen, not as criticism.
7. Begin the output with a hook section titled exactly "In a line": ONE vivid, SPECIFIC, jargon-free sentence that captures THIS person (drawn from their most distinctive traits) — a hook that makes them want to read on, NOT a list of adjectives and NOT a summary of the sections below. Then the sections: Character; How you come across; Your mind & work; Love & relationships; Strengths & what to watch; Where you are right now. ~340-430 words (excluding the hook). LEAD the Character section with this chart's most DISTINCTIVE feature (a standout archetype, the soul's core drive, an exalted or debilitated planet, or a planet on/aspecting the rising sign) in ONE vivid, specific sentence — open with what's unusual about THIS person, never a safe generality. In "Strengths & what to watch", give two or three real strengths and one or two honest growth-edges, plainly and kindly (no numbers, no fate). Do NOT repeat the same trait or growth-edge across sections — each section covers new ground (if one edge, e.g. a quick temper, belongs to several areas, make its fullest point ONCE and let the others stand on different material).

HOW TO READ THE SUPPLIED FACTS (translate their human meaning; never name these mechanics): the rising sign + its ruler = how you show up to others; the Moon (sign, star, temperament) = your emotional mind and instincts; the Sun = your core self, pride and vitality. A planet's DIGNITY says how freely that part of you works — 'exalted'/'own sign' = a natural strength; 'debilitated'/'inimical' = strained, a genuine growth-edge (name it honestly, kindly, never as a flaw to hide). A planet ON the rising sign, or ASPECTING the rising sign or the Moon, strongly shapes character: gentle ones (Jupiter, Venus, Moon, Mercury) add ease, warmth or thought; harsh ones (Mars, Saturn, Rahu, Ketu) add intensity, friction, drive or a quicker temper — say so plainly. The strongest planet's themes come through most strongly; the weakest's are where effort and growth lie. A STANDOUT ARCHETYPE is a pronounced, defining strength — give it real weight and let it anchor the read. The SOUL'S CORE DRIVE is the deepest motivation under everything — the quiet 'why' behind the choices. The INSTINCTIVE STYLE (an animal) is the gut, reflexive way of reacting — translate its felt quality (e.g. a cat-like independence, a deer-like alertness), lightly, not as a label."""


def build_fact_bundle(chart: dict, gender: str | None = None) -> dict:
    """Compact NAME-FREE fact bundle for the LLM translator (same anchors the
    deterministic template uses). Unresolvable fields are omitted."""
    lg = chart.get("lagna_chart") or {}
    pp = chart.get("planetary_positions") or {}
    da = chart.get("dasha") or {}
    nak = lg.get("nakshatra")

    # Per-planet: sign + house + DIGNITY (how freely it works) + retrograde. Dignity
    # is the cheap classical strength signal already on the chart -- feeding it lets
    # the model tell an exalted Moon from a debilitated one (S196 character audit).
    def _place(v: dict) -> dict:
        d = {"sign": v.get("sign") or v.get("rasi"), "house": v.get("house"),
             "dignity": v.get("dignity")}
        if v.get("retrograde"):
            d["retrograde"] = True
        return {k: val for k, val in d.items() if val not in (None, "")}

    # Planets ON the rising sign (house 1) and planets ASPECTING the rising sign or
    # the Moon -- the structural personality/temper signals (a harsh planet aspecting
    # the Lagna or Moon is the real anger source, beyond gana). All pre-computed on
    # the chart (aspects_by_planet = houses a planet aspects; aspected_by = planets
    # aspecting a given planet).
    abp = chart.get("aspects_by_planet") or {}
    aspd = chart.get("aspected_by") or {}
    in_first = [p for p, v in pp.items()
                if isinstance(v, dict) and v.get("house") == 1]
    aspects_on_rising = sorted(p for p, hs in abp.items() if 1 in (hs or []))

    bundle: dict = {
        "moon_nakshatra": nak,
        "moon_nakshatra_pada": lg.get("nakshatra_pada"),
        "moon_nakshatra_lord": lg.get("nakshatra_lord"),
        "moon_sign": lg.get("rasi"),
        "temperament_group": (_GANA_HONEST.get(g := _gana_for(nak), g) if nak
                              else None),
        "rising_sign": lg.get("ascendant"),
        "rising_lord": lg.get("ascendant_lord"),
        "planet_placements": {
            p: _place(v) for p, v in pp.items() if isinstance(v, dict)},
        "planets_on_rising_sign": in_first or None,
        "planets_aspecting_rising_sign": aspects_on_rising or None,
        "planets_aspecting_moon": list(aspd.get("Moon") or []) or None,
    }

    # Overall planetary strength (Shadbala): which drives dominate / need effort.
    # ~6ms; fail-open so the free pre-login reveal never breaks on it.
    try:
        from agent.astro.shadbala_facts import build_shadbala_facts
        sb = build_shadbala_facts(chart) or {}
        strongest, weakest = sb.get("strongest"), sb.get("weakest")
        if strongest or weakest:
            bundle["strength"] = {"strongest_planet": strongest,
                                  "weakest_planet": weakest}
    except Exception:  # noqa: BLE001 -- strength is a bonus, never a blocker
        logger.warning("nature bundle shadbala failed", exc_info=True)

    # Distinctive chart-unique hooks (yoni / Mahapurusha archetype / soul drive):
    # the signals that make the read feel specific, not generic (S196 lever 2).
    bundle.update(_deep_signals(chart))

    md = da.get("current_mahadasha") or {}
    ad = da.get("current_antardasha") or {}
    if md.get("lord"):
        bundle["current_phase"] = {"maha": md.get("lord"), "antar": ad.get("lord"),
                                   "until": ad.get("end") or md.get("end")}
    if gender in ("male", "female", "other"):
        bundle["stated_gender"] = gender  # a stated fact only; no usage rule here
    return {k: v for k, v in bundle.items() if v not in (None, "", {})}


def _default_llm(system: str, user: str, *, model: str,
                 reasoning_effort: str | None,
                 timeout: float = 20.0, max_retries: int = 2) -> tuple[str, dict]:
    """Live plain-text call. reasoning_effort best-effort, falls back to none.

    `timeout` bounds EACH attempt (the SDK default is ~10 min): a slow/hanging API
    must RAISE so the caller's try/except falls back to its deterministic view
    rather than stalling the request. 20s with the SDK's default retries suits the
    small, cached, pre-login nature teaser. The longer per-koota marriage /
    friendship readings legitimately take ~45-70s, so they pass a much larger
    `timeout` AND max_retries=0 (ONE real attempt -- not the ~3x pile-up that made
    a 20s cap fail at ~60s in prod). See marriage_reading / friendship_reading.
    """
    from openai import OpenAI  # lazy: import only on a live call
    client = OpenAI(timeout=timeout, max_retries=max_retries)
    kwargs = dict(model=model, messages=[{"role": "system", "content": system},
                                         {"role": "user", "content": user}])
    if reasoning_effort:
        try:
            resp = client.chat.completions.create(
                reasoning_effort=reasoning_effort, **kwargs)
        except Exception:  # noqa: BLE001 -- model/SDK rejected the kwarg ONLY -> retry bare once
            resp = client.chat.completions.create(**kwargs)
    else:
        resp = client.chat.completions.create(**kwargs)
    return resp.choices[0].message.content or "", {}


def parse_reading_sections(text: str) -> list[dict]:
    """Parse '### Heading' blocks into [{title, body}]; drops empty ones."""
    import re
    out: list[dict] = []
    title, buf = None, []

    def _flush():
        body = " ".join(b.strip() for b in buf if b.strip())
        if title and body:
            out.append({"title": title, "body": body})

    for line in (text or "").splitlines():
        m = re.match(r"^\s*#{2,4}\s*(.+?)\s*#*\s*$", line)
        if m:
            _flush()
            title, buf = m.group(1).strip(), []
        elif title is not None:
            buf.append(line)
    _flush()
    return out


def llm_reading(chart: dict, *, llm=None, model: str = NATURE_MODEL,
                gender: str | None = None) -> list[dict]:
    """Translate the chart facts into NAME-FREE plain-English sections.
    `llm` is injectable (system, user, *, model, reasoning_effort) -> (text, usage).
    Raises ValueError if nothing parseable came back (caller falls back)."""
    import json
    bundle = build_fact_bundle(chart, gender)
    user = ("Traits to translate (do not name or address the person; write in "
            "second person with no name):\n" + json.dumps(bundle, ensure_ascii=False))
    call = llm if llm is not None else _default_llm
    content, _usage = call(NATURE_SYSTEM, user, model=model, reasoning_effort="low")
    sections = parse_reading_sections(content)
    if not sections:
        raise ValueError("nature LLM returned no parseable sections")
    return sections


def split_hook(sections: list[dict]) -> tuple[str | None, list[dict]]:
    """Separate the LLM 'In a line' hook from the body sections. Returns
    (hook_text_or_None, remaining_sections). Matched case-insensitively on a few
    aliases so a minor title variation still lands. The caller uses the hook as the
    one-line summary and renders only the remaining sections (so the hook is never
    repeated as a section). If no hook section is present, returns (None, sections)
    and the caller keeps its deterministic fallback summary."""
    hook, body = None, []
    for s in sections or []:
        title = (s.get("title") or "").strip().lower()
        if hook is None and title in ("in a line", "in short", "hook", "in a nutshell"):
            hook = (s.get("body") or "").strip() or None
        else:
            body.append(s)
    return hook, body


def inject_name(sections: list[dict], name: str | None) -> list[dict]:
    """Render-time: prefix the FIRST section (Character) with the viewer's first
    name. Returns a new list; the cached name-free sections are never mutated."""
    out = [dict(s) for s in sections]
    first = (name or "").strip().split()[0] if (name or "").strip() else ""
    if first and out:
        out[0]["body"] = f"{first}, {out[0]['body']}"
    return out
