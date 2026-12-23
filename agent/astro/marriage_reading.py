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
(S182 Phase 2): the MC `compatibility`-role units ARE the koota doctrine. MC is
a permanent active book, so the doctrine is normally present; it is empty only
under the global kill-switch (ASTRO_CORPUS_MINIMAL=1, BPHS-only baseline) -- then
there is no doctrine to ground on and the caller skips the reading (fail-open).

Python 3.11. No network except the one live LLM call (injectable for tests).
"""
from __future__ import annotations

import logging

from agent.astro import corpus_registry
from agent.astro.payload_builder import strip_devanagari
# Reuse the nature teaser's section parser + live-call shape (one house style).
from agent.astro.nature_teaser import parse_reading_sections, _default_llm

logger = logging.getLogger(__name__)

__all__ = ["MARRIAGE_READING_MODEL", "MARRIAGE_READING_TIMEOUT",
           "collect_koota_doctrine", "rank_doctrine", "llm_marriage_reading"]

MARRIAGE_READING_MODEL = "gpt-6-luna"
# The per-koota reading legitimately takes ~45-70s (a reasoning model writing a
# grounded paragraph for each of the 8 kootas + an overall), so it needs far more
# than the nature teaser's 20s. Generously bounded + a SINGLE attempt (the live
# default path passes max_retries=0) so a genuinely hung call still RAISES and the
# web caller falls back to the deterministic view rather than stalling. This is
# the fix for the prod APITimeoutError: the shared 20s cap x SDK retries died at
# ~61s before the reading could finish.
MARRIAGE_READING_TIMEOUT = 120.0

# ── plain-English glosses for the classical category names (transparent lookup,
# not content): the SAME category each koota calculator emits -> a word a layman
# reads. Sourced from the Muhurtha-Chinthamani's own English renderings (yoni
# animal list p.167; vashya speculum p.160) + standard ayurvedic nadi mapping.
_VARNA_GLOSS = {
    "Brahmin": "reflective, principled", "Kshatriya": "assertive, leading",
    "Vaishya": "practical, enterprising", "Shudra": "hard-working, service-minded",
}
_VASHYA_GLOSS = {
    "Chatushpada": "four-footed (quadruped) type", "Manava": "human type",
    "Jalachara": "water-dwelling type", "Vanachara": "wild / forest-roaming type",
    "Keeta": "insect type",
}
_YONI_GLOSS = {
    "Ashwa": "Horse", "Gaja": "Elephant", "Mesha": "Ram", "Sarpa": "Serpent",
    "Shwana": "Dog", "Marjara": "Cat", "Mushaka": "Rat", "Gow": "Cow",
    "Mahisha": "Buffalo", "Vyaghra": "Tiger", "Mriga": "Deer", "Vanara": "Monkey",
    "Nakula": "Mongoose", "Simha": "Lion",
}
_NADI_GLOSS = {
    "Adi": "Vata (air) pulse-group", "Madhya": "Pitta (fire) pulse-group",
    "Antya": "Kapha (water) pulse-group",
}
_GANA_GLOSS = {
    "Deva": "divine / gentle temperament", "Manushya": "human / balanced temperament",
    "Rakshasa": "intense / strong-willed temperament",
}

# What human axis each koota actually measures -- used (a) to say what the area
# is about, and (b) in BEYOND mode to tell the model which slice of each
# person's character is 'in alignment' with this koota (never the whole nature).
_KOOTA_THEME = {
    "Varna": "life-outlook, values and sense of purpose",
    "Vashya": "mutual influence, energy levels and give-and-take",
    "Tara": "shared fortune and each other's well-being",
    "Yoni": "instinctive temperament and physical chemistry",
    "GrahaMaitri": "mental rapport, thinking and communication",
    "Gana": "everyday temperament and disposition",
    "Bhakoot": "emotional bond, home and family life",
    "Nadi": "constitution, vitality and health",
}


def _gloss(table: dict, val) -> str:
    """'<plain> (<Raw>)' if we have a gloss, else the raw value, else '?'."""
    if not val:
        return "unknown"
    g = table.get(val)
    return f"{g} ({val})" if g else str(val)


def _describe_pairing(key: str, p: dict) -> tuple[str, str] | None:
    """(types_line, relation_line) in plain words for one koota, from the raw
    pairing marriage_facts surfaced. None if there is no pairing data (older
    facts / tests) -- the prompt then falls back to score-only."""
    if not p:
        return None
    boy, girl = p.get("boy"), p.get("girl")
    if boy is None and girl is None:
        return None
    if key == "Varna":
        types = f"groom: {_gloss(_VARNA_GLOSS, boy)}; bride: {_gloss(_VARNA_GLOSS, girl)}"
        rel = "the same class" if boy == girl else "two different classes"
    elif key == "Vashya":
        types = f"groom: {_gloss(_VASHYA_GLOSS, boy)}; bride: {_gloss(_VASHYA_GLOSS, girl)}"
        rel = "the same type" if boy == girl else "two different types"
    elif key == "Tara":
        types = (f"groom's star toward bride: {boy}; bride's star toward groom: {girl}")
        bl, gl = str(boy).upper(), str(girl).upper()
        if bl == "AUSPICIOUS" and gl == "AUSPICIOUS":
            rel = "both directions auspicious"
        elif bl == "INAUSPICIOUS" and gl == "INAUSPICIOUS":
            rel = "both directions inauspicious"
        else:
            rel = "one direction auspicious, the other not"
    elif key == "Yoni":
        types = f"groom: {_gloss(_YONI_GLOSS, boy)}; bride: {_gloss(_YONI_GLOSS, girl)}"
        rel = ("the same animal (closest match)" if p.get("same")
               else "two different animal natures")
    elif key == "GrahaMaitri":
        types = f"groom's ruling planet: {boy}; bride's ruling planet: {girl}"
        br, gr = p.get("boy_rel"), p.get("girl_rel")
        if boy == girl or "same_lord" in (br or "", gr or ""):
            rel = "ruled by the same planet"
        else:
            rel = f"the two planets regard each other as {br}/{gr}"
    elif key == "Gana":
        types = f"groom: {_gloss(_GANA_GLOSS, boy)}; bride: {_gloss(_GANA_GLOSS, girl)}"
        rel = "the same temperament group" if boy == girl else "different temperament groups"
    elif key == "Bhakoot":
        types = f"groom's Moon sign: {boy}; bride's Moon sign: {girl}"
        if p.get("cancellation"):
            rel = "a sign-distance caution that is classically cancelled"
        elif p.get("dosha_type"):
            rel = "an adverse sign-distance pattern (a classical caution)"
        else:
            rel = "a favourable sign distance"
    elif key == "Nadi":
        types = f"groom: {_gloss(_NADI_GLOSS, boy)}; bride: {_gloss(_NADI_GLOSS, girl)}"
        rel = ("the SAME pulse-group (classically a caution for health & children)"
               if p.get("dosha") else "different pulse-groups (classically favourable)")
    else:
        return None
    return types, rel


_FORMAT_RULE = (
    "Format: START with a '### In short' section (2-3 plain sentences: the overall "
    "leaning, then name the couple's strongest one or two areas and the one or two "
    "soft spots, in everyday-life terms, no scores). THEN one '### <area name>' "
    "heading per area, in the order given, using the exact area name, then the "
    "paragraph. END with a '### Overall' section (3-4 sentences, the honest overall "
    "picture; do not merely repeat 'In short').")

MARRIAGE_READING_SYSTEM = """You explain a traditional Indian marriage-compatibility result (Guna Milan) to a couple who know nothing about astrology. You are given eight areas. For each you get: the two classical 'types' this couple falls into on that area, how those two types relate (for example the same, well-matched, or opposed), what human axis that area measures, this couple's score out of the area's maximum, and the classical source text.

Write one descriptive paragraph per area (about 3-5 sentences), then a brief overall. Open each area by saying in plain words whether it is a clear strength, a soft spot to be aware of, or roughly neutral for this couple, then use the rest of the paragraph for what that means in their everyday life. Do NOT re-explain how the point system works, and do not restate the 'X out of Y' mechanics each area -- the score is already shown beside the heading.
- Plain, everyday English only. No astrology jargon, no Sanskrit, no technical terms; if a term is unavoidable, explain it in a few words.
- Name the two types in plain words and explain what THIS SPECIFIC pairing classically means for the couple on that area's axis -- the understanding, friction or ease it tends to bring in everyday life. Be concrete and readable, the way a seasoned astrologer would describe that exact combination, not a one-line verdict.
- Some areas carry old SYMBOLIC labels -- an animal, an 'insect' or 'human' type, a body-humour group, a ruling planet. These are traditional scoring tokens, NOT descriptions of either person. Never make such a label the subject of a sentence or suggest it describes who someone is, and never name a ruling planet. Lead with what the pairing MEANS for the couple on that axis; mention a traditional label at most once, in passing, clearly flagged as an old symbolic name.
- The two types, their relationship, and the score are your ANCHOR and the verdict: describe what they mean, do not soften a weak match into vagueness. A low score is a genuine weak spot -- say so plainly; a strong one, say that too.
- Ground every explanation in the two types, their stated relationship, this area's axis, and the supplied source. Describe the received meaning of this pairing; do not invent a rule the tradition does not hold.
- Do not invent an overall rating word (such as 'excellent', 'average' or 'poor') or your own score band; describe the picture in plain words and leave the single headline rating to the score shown.

""" + _FORMAT_RULE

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
    LLM. EMPTY only under the global kill-switch (ASTRO_CORPUS_MINIMAL=1): there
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
    """The user message: the eight areas with THIS couple's specific type-pairing
    + relationship + axis + real score/max, the overall total, and the classical
    source block. Returns (prompt, unit_ids)."""
    lines = ["THE EIGHT AREAS (write one '### <area name>' section each, in THIS "
             "order, using the exact area name). For each area:\n"]
    for k in (facts.get("kootas") or []):
        label = k.get("label") or k.get("koota")
        key = k.get("koota")
        about = f" — {k['covers']}" if k.get("covers") else ""
        lines.append(f"\n- {label}{about}")
        theme = _KOOTA_THEME.get(key)
        if theme:
            lines.append(f"  area axis: {theme}")
        desc = _describe_pairing(key, k.get("pairing") or {})
        if desc:
            types_line, relation_line = desc
            lines.append(f"  the two types: {types_line}")
            lines.append(f"  how the two types relate: {relation_line}")
        lines.append(f"  this couple's score: {_floor0(k.get('score'))} / {k.get('max')}")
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
    # The live default path gets the long, single-attempt timeout (this reading is
    # slow by design); an injected test `llm` keeps the plain contract (no timeout
    # kwarg), so stubs are unaffected.
    if llm is not None:
        content, _usage = llm(MARRIAGE_READING_SYSTEM, user, model=model,
                              reasoning_effort="low")
    else:
        content, _usage = _default_llm(MARRIAGE_READING_SYSTEM, user, model=model,
                                       reasoning_effort="low",
                                       timeout=MARRIAGE_READING_TIMEOUT,
                                       max_retries=0)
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
