"""Marriage per-koota INTERPRETER (S182 NEXT #4 -- "the original trigger").

Turns the deterministic Guna Milan result (the 36-point Ashtakoot score + the 8
per-koota values, computed by agent.astro.marriage_facts) into a warm, plain,
NON-FATALISTIC, explained reading -- each koota a real pointer, GROUNDED in and
ATTRIBUTED to the Muhurtha-Chinthamani (MC) koota doctrine, not invented.

This is the LLM layer the deterministic Marriage tab lacked. It does NOT replace
the deterministic breakdown or the 36 number (those stay, S181 lock); it ADDS an
explained reading beside them. Pattern copied from nature_teaser.llm_reading:
injectable LLM, bounded timeout, parses sections, and the CALLER fails OPEN (no
reading -> the deterministic view still renders).

GROUNDING / HONESTY (do not weaken -- the S181/S182 non-fatalistic locks):
  - Every koota explanation is grounded in the supplied MC doctrine text; the
    model invents no rule the text does not state, and attributes to the book.
  - Tendencies, never a verdict: a low/zero koota is "an area worth attention /
    a conversation", NEVER "incompatible" or "don't marry". The 36 number is
    context, not a gate.
  - Plain language for a layman; Sanskrit koota names explained in-line.

RETRIEVAL is deterministic tagged selection (S166), multi-book via corpus_registry
(S182 Phase 2): the MC `compatibility`-role units ARE the koota doctrine. Empty
when the MC book is not registered (ASTRO_CORPUS_MC off) -- then there is no
doctrine to ground on and the caller skips the reading (fail-open), so this
module is inert until MC is flipped on, exactly like the rest of Phase 2.

Python 3.11. No network except the one live LLM call (injectable for tests).
"""
from __future__ import annotations

import logging

from agent.astro import corpus_registry
from agent.astro.payload_builder import strip_devanagari
# Reuse the nature teaser's section parser + live-call shape (one house style).
from agent.astro.nature_teaser import parse_reading_sections, _default_llm

logger = logging.getLogger(__name__)

__all__ = ["MARRIAGE_READING_MODEL", "collect_koota_doctrine",
           "match_doctrine_per_koota", "llm_marriage_reading"]

MARRIAGE_READING_MODEL = "gpt-6-luna"

MARRIAGE_READING_SYSTEM = """You help a couple understand a traditional Indian marriage-compatibility reading (Guna Milan) in warm, plain, everyday English. You are given, per area: what the area is about, this couple's score, and a short extract of the classical source. TRANSLATE each area into a plain, human, practical insight for THIS couple. You are a translator and a friend, not a textbook.

HARD RULES:
1. PLAIN ENGLISH ONLY, for someone who knows nothing about astrology. NEVER quote, paraphrase, or recite the source's rules, point values, scoring method, Sanskrit terms, star/sign names, or "if X then Y guna" mechanics. The reader must never meet a word or rule they'd have to look up. The source extract is BACKGROUND for you to understand the area -- never material to copy out.
2. Say what the area means for a real relationship, and what THIS couple's result tends to mean for them day to day -- concrete, everyday texture (how it actually shows up: communication, routines, feeling understood, handling stress), not theory.
3. Use the score only as strong / solid / partial / an area to nurture -- in words, never numbers, never "out of". Do not state the points; the reader sees those separately.
4. NON-FATALISTIC, always. Tendencies and talking points, never a verdict. A low area is "worth some gentle attention / a conversation", NEVER "incompatible", "a bad match", or "don't marry". Never tell them what to decide.
5. Warm, specific, honest, second person ("you two"). 1-2 sentences per area. No padding, no repetition between areas.

FORMAT: one '### <area name>' heading per area you are given, in the given order, using the exact area name I give you (no scores in the heading), then a 1-2 sentence plain insight. End with '### Overall': 2-3 warm sentences on the whole picture, non-fatalistic, closing that this is guidance to talk through together, not a verdict. (You may note once, gently, that this follows a classical Indian matching tradition -- without naming rules or numbers.)"""

# Name variants to match a computed koota to its source extract (retrieval only;
# transparent lookup, not content). Keys are the marriage_facts koota keys.
_KOOTA_NAME_ALIASES: dict[str, tuple[str, ...]] = {
    "Varna": ("varna",),
    "Vashya": ("vashya", "vasya"),
    "Tara": ("tara",),
    "Yoni": ("yoni",),
    "GrahaMaitri": ("graha", "maitri"),
    "Gana": ("gana",),
    "Bhakoot": ("bhakoot", "bhakuta", "bhakut", "bhakoota"),
    "Nadi": ("nadi",),
}


def collect_koota_doctrine() -> list[dict]:
    """The MC `compatibility`-role units -- the Guna Milan koota doctrine -- as
    [{unit_id, text}], in corpus order, Devanagari stripped. Deterministic, no
    LLM. EMPTY when the MC book is not registered (ASTRO_CORPUS_MC off): there
    is then no doctrine to ground on and the caller skips the reading.

    Selection is by ROLE, not by a hardcoded per-koota unit map (S182): every
    unit the role tagger marked `compatibility` comes in, so re-ingesting MC or
    refining the role rule changes what grounds the reading WITHOUT editing this
    module."""
    try:
        tags = corpus_registry.load_merged_domain_tags()
        compat_unit_ids = [
            u["unit_id"] for u in tags.get("units", [])
            if u.get("book_id") == "mc" and "compatibility" in (u.get("roles") or [])
        ]
        if not compat_unit_ids:
            return []
        index = {u["unit_id"]: u for u in corpus_registry.load_merged_chapter_index()}
        out: list[dict] = []
        for uid in compat_unit_ids:
            u = index.get(uid)
            if not u:
                continue
            text = strip_devanagari(u.get("text") or "")
            if text.strip():
                out.append({"unit_id": uid, "text": text})
        return out
    except corpus_registry.CorpusError:
        logger.warning("collect_koota_doctrine: corpus read failed", exc_info=True)
        return []


_BAND_WORD = {"supportive": "strong", "partial": "partial",
              "mindful": "an area to nurture"}


def _band_word(k: dict) -> str:
    """Plain band word from a koota's level/score (never a number for the LLM)."""
    try:
        if k.get("score") is not None and k.get("max") and k["score"] >= k["max"]:
            return "strong"
    except TypeError:
        pass
    return _BAND_WORD.get(k.get("level"), "partial")


def match_doctrine_per_koota(facts: dict, doctrine: list[dict], *,
                             max_chars_per_koota: int = 2_800) -> list[dict]:
    """For each computed koota, attach ONLY the source extract(s) that name it
    (alias match on the unit text) -- focused grounding, not the whole book.

    This both keeps each koota's explanation on-point AND cuts the prompt from
    ~all-138-units to a few short per-koota extracts (the latency + parroting
    fix). A koota that matches no extract gets source="" and is still explained
    from its plain `covers` meaning. Returns one dict per koota, in order:
    {koota, label, about, band, source}.
    """
    out: list[dict] = []
    for k in (facts.get("kootas") or []):
        key = k.get("koota") or ""
        aliases = _KOOTA_NAME_ALIASES.get(key, (key.lower(),))
        buf: list[str] = []
        used = 0
        for d in doctrine:
            low = (d.get("text") or "").lower()
            if any(a in low for a in aliases):
                chunk = d["text"].strip()
                if used + len(chunk) > max_chars_per_koota and buf:
                    break
                buf.append(chunk)
                used += len(chunk) + 2
        out.append({
            "koota": key,
            "label": k.get("label") or key,
            "about": k.get("covers"),
            "band": _band_word(k),
            "source": "\n".join(buf),
        })
    return out


def _build_user_prompt(areas: list[dict], facts: dict) -> str:
    """The user message: per-area translate-this blocks + a compact whole-picture
    line. No raw point tables -- the LLM is told the band in words, not numbers."""
    lines = ["AREAS TO TRANSLATE (one '### <area name>' section each, in order):\n"]
    for a in areas:
        lines.append(f"AREA: {a['label']}")
        if a.get("about"):
            lines.append(f"  what it's about: {a['about']}")
        lines.append(f"  this couple: {a['band']}")
        if a.get("source"):
            lines.append(f"  classical background (understand, do NOT quote): {a['source']}")
        lines.append("")
    mg = facts.get("mangal") or {}
    band = facts.get("band")
    whole = f"WHOLE PICTURE: overall this is a '{band}' match in the tradition."
    if isinstance(mg, dict) and mg.get("mutual"):
        whole += " Both carry the same Mars (Mangal) pattern, which the tradition says balances out between them."
    lines.append(whole)
    return "\n".join(lines)


def llm_marriage_reading(facts: dict, doctrine: list[dict], *, llm=None,
                         model: str = MARRIAGE_READING_MODEL) -> dict:
    """Build the plain-English, non-fatalistic per-koota reading.

    `llm` is injectable (system, user, *, model, reasoning_effort) -> (text,
    usage), defaulting to the live OpenAI call. Raises ValueError if the doctrine
    is empty (nothing to ground on) or the model returns nothing parseable -- the
    CALLER (web.service) catches and falls back to the deterministic view.

    Each returned section is ENRICHED with the matching koota's score so the UI
    can show "label - N/M" in the heading WITHOUT the LLM ever emitting a number
    (robust: the backend owns the score, the LLM owns the prose). The 'Overall'
    section carries no score.

    Returns {sections: [{title, body, label?, score?, max?, level?}],
             cited_units: [...], model: str}.
    """
    if not doctrine:
        raise ValueError("no koota doctrine available (MC book not registered?)")
    areas = match_doctrine_per_koota(facts, doctrine)
    user = _build_user_prompt(areas, facts)
    call = llm if llm is not None else _default_llm
    content, _usage = call(MARRIAGE_READING_SYSTEM, user, model=model,
                           reasoning_effort="low")
    sections = parse_reading_sections(content)
    if not sections:
        raise ValueError("marriage reading LLM returned no parseable sections")

    # Enrich each section with the koota it explains (match the heading to a
    # computed koota by name), so the UI shows the score inline. The score is
    # taken from facts, never from the model's text.
    by_name = {k.get("koota"): k for k in (facts.get("kootas") or [])}
    for sec in sections:
        title_low = (sec.get("title") or "").lower()
        for key, k in by_name.items():
            aliases = _KOOTA_NAME_ALIASES.get(key, (str(key).lower(),))
            if any(a in title_low for a in aliases):
                sec["label"] = k.get("label")
                sec["score"] = k.get("score")
                sec["max"] = k.get("max")
                sec["level"] = k.get("level")
                break

    # cited_units: only the extracts actually fed (the matched ones), deduped.
    cited = []
    seen = set()
    for a in areas:
        for d in doctrine:
            if d["text"].strip() and d["text"].strip() in a["source"] and d["unit_id"] not in seen:
                seen.add(d["unit_id"])
                cited.append(d["unit_id"])
    return {
        "sections": sections,
        "cited_units": cited,
        "model": model,
    }
