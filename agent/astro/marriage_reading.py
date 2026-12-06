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
           "rank_doctrine", "llm_marriage_reading"]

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


def _area_bands(facts: dict) -> list[dict]:
    """The eight areas as {koota,label,about,band} -- band in WORDS, never a
    number (the prose must not quote scores)."""
    return [{"koota": k.get("koota"), "label": k.get("label") or k.get("koota"),
             "about": k.get("covers"), "band": _band_word(k)}
            for k in (facts.get("kootas") or [])]


def rank_doctrine(doctrine: list[dict]) -> list[dict]:
    """Interpretive 'Notes' units FIRST (the plain, explainable doctrine), then
    the rest in corpus order. So if a length cap bites it trims the raw
    verse/scoring tail, NEVER a koota's Notes -- the coverage guarantee that the
    earlier per-koota name-match broke (GrahaMaitri/Bhakoot Notes don't even name
    their koota, so name-matching could never find them; feeding the whole,
    Notes-first, does)."""
    notes = [d for d in doctrine if "notes" in (d.get("text") or "").lower()]
    rest = [d for d in doctrine if "notes" not in (d.get("text") or "").lower()]
    return notes + rest


def _doctrine_block(doctrine: list[dict], *, max_chars: int = 120_000) -> tuple[str, list[str]]:
    """Join ranked doctrine into one block; return (text, included_unit_ids).

    The whole koota doctrine is ~92k chars (~23k tokens, measured), so the 120k
    cap includes ALL of it today -- a COVERAGE-first choice: every koota's Notes
    reaches the interpreter, including GrahaMaitri's and Bhakoot's, whose Notes
    don't name their koota and so can't be found by matching. The cap is only a
    safety bound against an unexpectedly huge future corpus; if it ever bites it
    trims WHOLE trailing units (never mid-unit, Notes-first so the interpretive
    content is never what's dropped) and records how many were omitted. If live
    latency proves too high, the right optimisation is a stored koota->Notes
    mapping (focused retrieval), NOT lowering this cap blindly."""
    parts: list[str] = []
    included: list[str] = []
    used = 0
    for d in doctrine:
        chunk = d["text"].strip()
        if used + len(chunk) > max_chars and parts:
            break
        parts.append(chunk)
        included.append(d["unit_id"])
        used += len(chunk) + 2
    block = "\n\n".join(parts)
    dropped = len(doctrine) - len(parts)
    if dropped:
        block += f"\n\n[{dropped} further source unit(s) omitted for length]"
    return block, included


def _build_user_prompt(facts: dict, doctrine: list[dict]) -> tuple[str, list[str]]:
    """The user message: the eight areas (name + this couple's band word, NO
    numbers) + one Notes-first classical-source block to translate from.
    Returns (prompt, included_unit_ids)."""
    areas = _area_bands(facts)
    lines = ["THE EIGHT AREAS -- write one '### <area name>' section each, in THIS "
             "order, using the exact area name. The band is this couple's result:\n"]
    for a in areas:
        about = f" — {a['about']}" if a.get("about") else ""
        lines.append(f"- {a['label']}{about}: {a['band']}")
    mg = facts.get("mangal") or {}
    whole = f"\nWHOLE PICTURE: overall a '{facts.get('band')}' match in the tradition."
    if isinstance(mg, dict) and mg.get("mutual"):
        whole += (" Both carry the same Mars (Mangal) pattern, which the tradition "
                  "says balances out between them.")
    lines.append(whole)
    block, included = _doctrine_block(rank_doctrine(doctrine))
    lines.append("\nCLASSICAL SOURCE (background to understand each area; translate "
                 "to plain meaning — do NOT quote, recite, or copy its rules, "
                 "numbers or Sanskrit):\n" + block)
    return "\n".join(lines), included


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
    user, included_units = _build_user_prompt(facts, doctrine)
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

    return {
        "sections": sections,
        "cited_units": included_units,
        "model": model,
    }
