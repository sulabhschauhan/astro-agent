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

MARRIAGE_READING_SYSTEM = """You explain a traditional Indian marriage-compatibility result (Guna Milan) to a couple who know nothing about astrology. You are given the eight areas, each with this couple's score out of its maximum (a numeric measure of how well they fit in that area), the overall total out of 36, and the classical source text.

Write one short section per area, then a brief overall.
- Plain, everyday English only. No astrology jargon, no Sanskrit, no technical terms; if a term is unavoidable, explain it in a few words.
- Read each score yourself and say honestly what it means for this couple in practical, everyday terms. A low score is a genuine weak spot -- say so plainly; a strong overall or a poor one, name it as it is. Ground your explanation in the supplied source; do not invent rules it does not contain.

Format: one '### <area name>' heading per area, in the order given, using the exact area name, then 1-2 sentences; end with a '### Overall' section."""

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


def _floor0(x):
    """A score never goes below zero: a negative value reads as 0."""
    return max(0, x) if isinstance(x, (int, float)) else x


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
    """The user message: the eight areas with this couple's real score/max, the
    overall total, and the classical source block. Returns (prompt, unit_ids)."""
    lines = ["THE EIGHT AREAS (write one '### <area name>' section each, in THIS "
             "order, using the exact area name). Each line: area — what it covers "
             "— this couple's score out of the maximum:\n"]
    for k in (facts.get("kootas") or []):
        label = k.get("label") or k.get("koota")
        about = f" — {k['covers']}" if k.get("covers") else ""
        lines.append(f"- {label}{about}: {_floor0(k.get('score'))} / {k.get('max')}")
    lines.append(f"\nOVERALL TOTAL: {_floor0(facts.get('total_score'))} / {facts.get('max_score')}.")
    mg = facts.get("mangal") or {}
    if isinstance(mg, dict) and mg.get("mutual"):
        lines.append("Both carry the same Mars (Mangal) placement pattern, which the "
                     "source says offsets between them.")
    block, included = _doctrine_block(rank_doctrine(doctrine))
    lines.append("\nCLASSICAL SOURCE (the koota doctrine, to ground your explanation; "
                 "explain it in plain words, do not copy it out):\n" + block)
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
                sec["score"] = _floor0(k.get("score"))
                sec["max"] = k.get("max")
                sec["level"] = k.get("level")
                break

    return {
        "sections": sections,
        "cited_units": included_units,
        "model": model,
    }
