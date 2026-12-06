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

import json
import logging

from agent.astro import corpus_registry
from agent.astro.payload_builder import strip_devanagari
# Reuse the nature teaser's section parser + live-call shape (one house style).
from agent.astro.nature_teaser import parse_reading_sections, _default_llm

logger = logging.getLogger(__name__)

__all__ = ["MARRIAGE_READING_MODEL", "collect_koota_doctrine",
           "build_koota_bundle", "llm_marriage_reading"]

MARRIAGE_READING_MODEL = "gpt-6-luna"

MARRIAGE_READING_SYSTEM = """You explain a Vedic 'Guna Milan' (Ashtakoot) marriage-compatibility result to a couple in warm, plain, everyday English. You are given (1) the computed result for THIS couple -- the eight koota scores, the total out of 36, and any Mangal (Mars) note -- and (2) the classical doctrine for the kootas from the Muhurtha-Chinthamani (MC). Write a short, explained reading.

HARD RULES:
1. GROUND every explanation in the supplied MC doctrine. Do NOT invent a rule, number or meaning the doctrine does not state. When you state what a koota governs or what a score means, it must come from that doctrine. Attribute to the classical text in the Overall (e.g. "the Muhurtha-Chinthamani holds that...").
2. NON-FATALISTIC, always. These are tendencies and talking points, never a verdict. A low or zero koota is "an area worth a conversation / some attention", NEVER "incompatible", "a bad match", or "don't marry". Never tell them what to decide. The total out of 36 is context, not a gate.
3. PLAIN language for someone who knows no astrology. Keep each Sanskrit koota name but explain it in-line in a few words the first time (e.g. "Nadi (health and temperament)"). No chart mechanics, no jargon they'd have to look up.
4. Tie each koota to THIS couple's actual score: say plainly whether it is strong, partial, or an area to be mindful of, and what that practically tends to mean for them day to day -- grounded in the doctrine.
5. Warm, specific, and honest. Second person ("you two"). Do not pad or repeat.

FORMAT: one '### <Koota name>' section per koota you were given (in the order given), each 1-3 sentences, then a final '### Overall' section (2-4 sentences) that names the total, gives a balanced, non-fatalistic read of the whole picture, attributes the method to the Muhurtha-Chinthamani, and ends on the note that this is guidance to talk through together, not a verdict."""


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


def build_koota_bundle(facts: dict) -> dict:
    """Compact, NAME-FREE computed result for the LLM: per-koota label + what it
    covers + this couple's score/max + level, the total/band, and the Mangal
    status. No chart internals -- only the already-computed Guna Milan facts."""
    kootas = [
        {"koota": k.get("label") or k.get("koota"),
         "covers": k.get("covers"),
         "score": k.get("score"), "max": k.get("max"),
         "level": k.get("level")}
        for k in (facts.get("kootas") or [])
    ]
    mg = facts.get("mangal") or {}
    bundle: dict = {
        "total_score": facts.get("total_score"),
        "max_score": facts.get("max_score"),
        "band": facts.get("band"),
        "kootas": kootas,
        "mangal_mutual": bool(mg.get("mutual")) if isinstance(mg, dict) else None,
        "doshas": list(facts.get("doshas") or []),
    }
    return {k: v for k, v in bundle.items() if v not in (None, [], "")}


def _doctrine_block(doctrine: list[dict], *, max_chars: int = 60_000) -> str:
    """Join the koota-doctrine units into one grounding block. max_chars is a
    safety bound on an unexpectedly large corpus (MC compatibility is ~16.7k
    approx-tokens today, far under this); it trims WHOLE trailing units and says
    so, never a mid-unit cut, so nothing is silently half-fed."""
    parts: list[str] = []
    used = 0
    trimmed = 0
    for d in doctrine:
        chunk = f"[{d['unit_id']}] {d['text']}".strip()
        if used + len(chunk) > max_chars and parts:
            trimmed = len(doctrine) - len(parts)
            break
        parts.append(chunk)
        used += len(chunk) + 2
    block = "\n\n".join(parts)
    if trimmed:
        block += f"\n\n[{trimmed} further doctrine unit(s) omitted for length]"
    return block


def llm_marriage_reading(facts: dict, doctrine: list[dict], *, llm=None,
                         model: str = MARRIAGE_READING_MODEL) -> dict:
    """Build the grounded, non-fatalistic per-koota reading.

    `llm` is injectable (system, user, *, model, reasoning_effort) -> (text,
    usage), defaulting to the live OpenAI call. Raises ValueError if the doctrine
    is empty (nothing to ground on) or the model returns nothing parseable -- the
    CALLER (web.service) catches and falls back to the deterministic view.

    Returns {sections: [{title, body}], cited_units: [...], model: str}.
    """
    if not doctrine:
        raise ValueError("no koota doctrine available (MC book not registered?)")
    bundle = build_koota_bundle(facts)
    user = (
        "THIS COUPLE'S COMPUTED GUNA MILAN RESULT (explain each koota against "
        "its score; do not recompute):\n"
        + json.dumps(bundle, ensure_ascii=False)
        + "\n\nMUHURTHA-CHINTHAMANI KOOTA DOCTRINE (ground every explanation in "
        "this; invent nothing beyond it):\n"
        + _doctrine_block(doctrine)
    )
    call = llm if llm is not None else _default_llm
    content, _usage = call(MARRIAGE_READING_SYSTEM, user, model=model,
                           reasoning_effort="low")
    sections = parse_reading_sections(content)
    if not sections:
        raise ValueError("marriage reading LLM returned no parseable sections")
    return {
        "sections": sections,
        "cited_units": [d["unit_id"] for d in doctrine],
        "model": model,
    }
