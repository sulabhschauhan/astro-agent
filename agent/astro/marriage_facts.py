"""Marriage Compatibility (Guna Milan) -- a RESTATE of the locked Ashtakoot calc.

No new calculation lives here. `compute_ashtakoot_compatibility` (36 points,
AstroSage-oracle-locked) and `compute_mangal_dosha` do all the arithmetic;
this module only (a) bridges two calculate_chart() outputs into the inputs
they need and (b) renders the result for lay readers.

FRAMING (ratified S181, tendencies-not-fate): the 36-point number is SHOWN as
informational context, never a gate or verdict. Zero / low kootas and doshas
are rendered as "areas to be mindful of" / "worth a conversation" -- never
"incompatible" or "don't marry". A disclaimer travels with every result.

Deterministic, no LLM, no I/O beyond the ephemeris. Does not touch the Q&A
pipeline.
"""
from __future__ import annotations

import logging

from agent.astro.friend_compatibility import _koota_natal_info_from_chart
from agent.calculations.compatibility.ashtakoot import (
    compute_ashtakoot_compatibility,
)
from agent.calculations.compatibility.mangal_dosha import compute_mangal_dosha

logger = logging.getLogger(__name__)

__all__ = ["build_marriage_compatibility", "render_marriage_compatibility"]

_SCHEMA = "marriage_compatibility/v1"

DISCLAIMER = (
    "This is a classical compatibility lens for reflection, not a verdict on "
    "your relationship. Real partnerships are shaped by communication, values "
    "and choices far beyond any chart score."
)

# Plain-language, country-neutral explanation of what "Mangal" (Manglik / Mars
# dosha) actually IS -- for a lay reader, especially outside India, who has never
# heard the term. Honest about its high base rate (research-verified: most charts
# carry it under the classical rules) so it never reads as a scary verdict.
# Shown only when the topic is relevant (at least one partner has the pattern).
MANGAL_EXPLAINER = (
    "About \u201cMangal\u201d: also called \u201cManglik\u201d or \u201cMars "
    "dosha\u201d, this is a traditional Indian marriage-matching idea \u2014 when "
    "Mars falls in certain positions in a birth chart, classical texts say it can "
    "add intensity or friction to married life. It is very common (most charts "
    "carry it under the classical rules), and the same texts list many conditions "
    "that soften or cancel it. Read it as one gentle point for reflection, never "
    "a barrier to marriage."
)

# Display order = classical order. (label with in-line gloss, what it covers).
_KOOTA_META = {
    "Varna": ("Varna (temperament & life outlook)",
              "how your inner outlook and sense of purpose line up"),
    "Vashya": ("Vashya (mutual influence)",
               "how naturally you sway and adapt to each other"),
    "Tara": ("Tara (well-being & luck together)",
             "how your birth stars support each other's wellbeing"),
    "Yoni": ("Yoni (physical & instinctive harmony)",
             "natural chemistry and comfort at an instinctive level"),
    "GrahaMaitri": ("Graha Maitri (mental rapport)",
                    "how well your minds and ways of thinking meet"),
    "Gana": ("Gana (temperament & style)",
             "whether your everyday temperaments flow together"),
    "Bhakoot": ("Bhakoot (emotional & family harmony)",
                "emotional bond, shared prosperity and family life"),
    "Nadi": ("Nadi (health & progeny harmony)",
             "constitutional balance, often read for health and children"),
}

_DOSHA_LABEL = {
    "Nadi_Dosha": "Nadi (health & progeny harmony)",
    "Bhakoot_Dwirdwadash": "Bhakoot, 2-12 pattern (emotional & family harmony)",
    "Bhakoot_NavPancham": "Bhakoot, 5-9 pattern (emotional & family harmony)",
    "Bhakoot_Shadashtak": "Bhakoot, 6-8 pattern (emotional & family harmony)",
}

# Level cut-off on score/max. 0 is the classical "no points" case; below half
# is a plain-language "partial". Presentation label only -- no doctrine, no gate.
_LOW_RATIO = 0.5


def _level(score: float, max_score: int) -> str:
    if score <= 0:
        return "mindful"
    if score / max_score < _LOW_RATIO:
        return "partial"
    return "supportive"


_LEVEL_LINE = {
    "supportive": "A supportive area for you two.",
    "partial": "Partly aligned -- some give-and-take helps here.",
    "mindful": "An area to be mindful of -- worth a conversation.",
}

_SIGNS = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra",
          "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces")


def _koota_pairing(key: str, d: dict, boy_sign: int, girl_sign: int) -> dict:
    """The SPECIFIC classical category each partner falls into on this koota --
    the per-pairing data the engine already computes in KootaResult.details and
    that the interpreter needs to describe WHAT this couple's match is (e.g.
    Vashya Keeta x Manava), not just the score. 'boy'/'girl' follow the groom/
    bride role slot (directional kootas are role-aware). Raw category names only;
    plain-English glossing is the interpreter's job (marriage_reading)."""
    d = d or {}
    if key == "Varna":
        return {"boy": d.get("boy_varna"), "girl": d.get("girl_varna")}
    if key == "Vashya":
        return {"boy": d.get("boy_vashya_group"), "girl": d.get("girl_vashya_group")}
    if key == "Tara":
        return {"boy": d.get("boy_to_girl_category"), "girl": d.get("girl_to_boy_category"),
                "boy_count": d.get("boy_to_girl_count"),
                "girl_count": d.get("girl_to_boy_count")}
    if key == "Yoni":
        return {"boy": d.get("boy_yoni"), "girl": d.get("girl_yoni"),
                "same": d.get("is_same_yoni")}
    if key == "GrahaMaitri":
        return {"boy": d.get("boy_moon_sign_lord"), "girl": d.get("girl_moon_sign_lord"),
                "boy_rel": d.get("boy_relation_to_girl_lord"),
                "girl_rel": d.get("girl_relation_to_boy_lord")}
    if key == "Gana":
        return {"boy": d.get("boy_gana"), "girl": d.get("girl_gana")}
    if key == "Bhakoot":
        bs = _SIGNS[boy_sign] if 0 <= boy_sign < 12 else None
        gs = _SIGNS[girl_sign] if 0 <= girl_sign < 12 else None
        return {"boy": bs, "girl": gs, "boy_lord": d.get("boy_moon_sign_lord"),
                "girl_lord": d.get("girl_moon_sign_lord"),
                "dosha_type": d.get("dosha_type"), "cancellation": d.get("cancellation")}
    if key == "Nadi":
        return {"boy": d.get("boy_nadi"), "girl": d.get("girl_nadi"),
                "dosha": d.get("dosha")}
    return {}


def _mangal_view(chart: dict) -> dict:
    """Restate compute_mangal_dosha for one native, framed softly."""
    m = compute_mangal_dosha(chart)
    if not m.has_dosha:
        status, line = "clear", "No Mangal (Mars) pattern in their chart."
    elif m.is_cancelled:
        status, line = "softened", (
            "Has a Mangal (Mars) pattern, but classical factors in their own "
            "chart soften it.")
    else:
        status, line = "present", (
            "Has a Mangal (Mars) pattern -- a gentle area for reflection, not "
            "a barrier.")
    return {
        "status": status, "line": line, "has_dosha": m.has_dosha,
        "is_cancelled": m.is_cancelled, "triggers": list(m.dosha_triggers),
        "cancellations": list(m.cancellations),
    }


def build_marriage_compatibility(chart_a: dict, chart_b: dict,
                                 a_role: str = "groom",
                                 a_time_confident: bool = True,
                                 b_time_confident: bool = True) -> dict:
    """Restate the Ashtakoot + Mangal results for two calculate_chart() dicts.

    a_role: which classical slot person A fills ("groom" -> boy, "bride" ->
    girl). The koota tables are directional (Tara, Vashya, Bhakoot...), so
    the slot assignment is passed through, never guessed.
    """
    if a_role not in ("groom", "bride"):
        raise ValueError(f"a_role must be 'groom' or 'bride', got {a_role!r}")
    info_a = _koota_natal_info_from_chart(chart_a)
    info_b = _koota_natal_info_from_chart(chart_b)
    boy, girl = (info_a, info_b) if a_role == "groom" else (info_b, info_a)
    res = compute_ashtakoot_compatibility(boy, girl)

    kootas = []
    for key, (label, covers) in _KOOTA_META.items():
        k = res.kootas[key]
        kootas.append({
            "koota": key, "label": label, "covers": covers,
            "score": k.score, "max": k.max_score,
            "level": _level(k.score, k.max_score),
            "pairing": _koota_pairing(key, k.details, boy.moon_sign, girl.moon_sign),
        })

    def person(chart, tc):
        bd = chart.get("birth_details") or {}
        lg = chart["lagna_chart"]
        return {"name": bd.get("name"), "moon_sign": lg["rasi"],
                "nakshatra": lg["nakshatra"], "time_confident": bool(tc)}

    ma, mb = _mangal_view(chart_a), _mangal_view(chart_b)
    return {
        "schema": _SCHEMA,
        "total_score": res.total_score,
        "max_score": res.max_score,
        "band": res.interpretation,
        "kootas": kootas,
        "doshas": list(res.doshas),
        "warnings": list(res.warnings),
        "mangal": {"a": ma, "b": mb,
                   "mutual": bool(ma["has_dosha"] and mb["has_dosha"]
                                  and not ma["is_cancelled"]
                                  and not mb["is_cancelled"])},
        "people": {"a": person(chart_a, a_time_confident),
                   "b": person(chart_b, b_time_confident)},
        "a_role": a_role,
    }


def render_marriage_compatibility(facts: dict) -> dict:
    """Render facts into the lay-facing, non-fatalistic view."""
    total, mx = facts["total_score"], facts["max_score"]
    band = "Preferable" if facts["band"] == "Preferable" else (
        "Moderate" if facts["band"].startswith("Marginal") else "Gentle effort")
    headline = f"{total:g} / {mx} — {band}"
    mindful = [k["label"] for k in facts["kootas"] if k["level"] == "mindful"]
    if mindful:
        one_line = "Areas worth a conversation: " + ", ".join(mindful) + "."
    else:
        one_line = "No area scored zero -- a broadly supportive classical picture."

    kootas = [dict(k, line=_LEVEL_LINE[k["level"]] + " It reflects "
                   + k["covers"] + ".") for k in facts["kootas"]]

    mindful_areas = [
        {"label": _DOSHA_LABEL.get(d, d),
         "line": "An area to be mindful of -- worth a conversation together."}
        for d in facts["doshas"]
    ]
    mg = facts["mangal"]
    names = {s: (facts["people"][s].get("name")
                 or ("Partner 1" if s == "a" else "Partner 2"))
             for s in ("a", "b")}
    mangal_lines = [{"who": names[s], "status": mg[s]["status"],
                     "line": mg[s]["line"]} for s in ("a", "b")]
    mangal_note = None
    if mg["mutual"]:
        # BPHS Ch.80 v48-49: when BOTH partners carry the pattern it "ceases to
        # have any effect". Override the per-person "gentle area" tail so the
        # lines don't contradict the mutual-offset note below.
        mangal_note = ("Both of you carry this same Mangal (Mars) pattern. "
                       "Classical texts treat that as mutually offsetting -- when "
                       "both partners have it, the concern is considered resolved.")
        mangal_lines = [{"who": names[s], "status": "offset",
                         "line": "Has a Mangal (Mars) pattern -- and so does your "
                                 "partner."} for s in ("a", "b")]
    # Plain-language explainer of WHAT Mangal means, for lay/non-Indian readers;
    # shown only when the topic is actually relevant (>=1 partner has it).
    mangal_explainer = (MANGAL_EXPLAINER
                        if any(mg[s]["status"] != "clear" for s in ("a", "b"))
                        else None)
    caveats = [DISCLAIMER]
    for s in ("a", "b"):
        if not facts["people"][s].get("time_confident"):
            caveats.append(
                f"{names[s]}'s birth time is uncertain; the Moon sign and star "
                "can shift if the time is off, so treat the score as approximate.")
    # Engine warnings (e.g. the Nadi cancellation note) are classical caveats;
    # softened wording is not applied to them, they carry no verdict language.
    caveats.extend(facts.get("warnings") or [])
    return {
        "headline": headline, "one_line": one_line,
        "total_score": total, "max_score": mx, "band": band,
        "kootas": kootas, "mindful_areas": mindful_areas,
        "mangal": mangal_lines, "mangal_note": mangal_note,
        "mangal_explainer": mangal_explainer,
        "caveats": caveats, "people": facts["people"],
    }
