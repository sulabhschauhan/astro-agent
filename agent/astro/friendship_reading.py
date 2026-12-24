"""Friendship INTERPRETER -- a warm plain-English reading of the friendship signals
(S183 NEXT #3).

The LLM layer the deterministic Friendship tab lacked. It TRANSLATES the signals
`friend_compatibility.build_friend_compatibility` already computes (mental rapport,
temperament, mutual well-being, optional 6/8 friction, and shared-circle house
overlays) into a warm, plain, honest reading -- the nature_teaser.llm_reading
pattern, NOT the corpus-grounded marriage_reading pattern.

WHY NO CORPUS GROUNDING (S183 decision, Sulabh): unlike marriage (which grounds
on the Muhurtha-Chinthamani's dedicated koota-matching section), BPHS has NO
"friend compatibility" interpretation doctrine. Its only friendship material is
the PLANETARY-friendship (naisargika/tatkalika) CALCULATION -- scattered,
technical, not a lay interpretation. friend_compatibility is itself an engineered
synthesis of oracle-validated per-koota signals, so the SIGNALS are the content;
a reading renders them, it does not need a source to quote. Forcing a grounding
that isn't there would repeat the muhurta-dilution mistake S183 fixed.

HONESTY POSTURE (do not weaken -- S175):
  - NO composite score / number / percentage, ever -- there is no oracle for a
    friendship total (friend_compatibility emits none; neither does this).
  - Tendencies between two people, never a verdict on the friendship and never
    a prediction. A friction signal is named plainly as a rough edge.
  - Platonic only -- companionship, understanding, shared circles; never romance.

FAIL-OPEN: raises if the model returns nothing parseable; the web caller catches
and the deterministic render still stands. Injectable LLM (no network in tests).

Python 3.11.
"""
from __future__ import annotations

import logging

# Reuse the nature teaser's section parser + live-call shape (one house style).
from agent.astro.nature_teaser import parse_reading_sections, _default_llm

logger = logging.getLogger(__name__)

__all__ = ["FRIENDSHIP_READING_MODEL", "FRIENDSHIP_READING_TIMEOUT",
           "llm_friendship_reading"]

FRIENDSHIP_READING_MODEL = "gpt-6-luna"
# Several warm paragraphs from a reasoning model -- smaller than the marriage
# reading but still well past the nature teaser's 20s. Generously bounded + a
# SINGLE attempt (the live default path passes max_retries=0) so a hung call still
# RAISES and the caller falls back to the deterministic view. Same class of fix as
# the marriage-reading prod APITimeoutError.
FRIENDSHIP_READING_TIMEOUT = 90.0

# Plain word for each signal valence (the same vocabulary friend_compatibility's
# renderer uses for its headline) -- so the prompt reads in plain English.
_VALENCE_WORD = {
    "strong": "easy and warm", "good": "comfortable",
    "mixed": "mixed", "friction": "effortful",
}

# Plain words for the raw temperament (gana) labels, so the model never receives
# the Sanskrit token and cannot foreground "Rakshasa" etc. as if it described a
# person (mirrors marriage_reading's _GANA_GLOSS).
_GANA_GLOSS = {
    "Deva": "gentle, easygoing", "Manushya": "balanced, even",
    "Rakshasa": "intense, strong-willed",
}

FRIENDSHIP_READING_SYSTEM = """You explain a two-person FRIENDSHIP compatibility reading in plain, warm, everyday English to two friends who know nothing about astrology. You are given a few 'signals', each with a plain label, how it reads (easy and warm / comfortable / mixed / effortful) and a short plain meaning; and possibly some 'shared-circle' notes. There is NO overall score, and you must NOT invent one or imply any number, percentage or rating.

Write one warm, descriptive paragraph per signal (about 3-5 sentences), in the order given, then a brief overall.
- Plain, everyday English only. No astrology jargon, no Sanskrit, no technical terms; if a term is unavoidable, explain it in a few words.
- Say honestly how each signal reads: name an effortful one plainly as a genuine rough edge, and an easy one warmly. These are tendencies between two people -- never a verdict on the friendship and never a prediction.
- This is a FRIENDSHIP, strictly platonic: keep it about companionship, understanding, communication, loyalty and shared circles. Never romance or attraction.
- Ground each paragraph in the supplied signal's meaning; do not invent a rule it does not state.
- Some signals carry old symbolic type labels (a temperament 'group', an animal, a planet). These are traditional tokens, NOT descriptions of either person; lead with what the signal MEANS for the two of them and never make such a label the subject of a sentence.

Format: START with a '### In short' section (2-3 plain sentences: the overall feel of the friendship and where it flows easily versus where it takes effort -- no number, no rating). THEN one '### <signal label>' heading per signal, in the order given, using the exact label; then a '### Shared circles' section ONLY if shared-circle notes are given; END with a '### Overall' section (2-3 honest sentences, no number; do not merely repeat 'In short')."""


def _names(people: dict) -> dict[str, str]:
    return {s: ((people.get(s) or {}).get("name") or
                ("Person 1" if s == "a" else "Person 2")) for s in ("a", "b")}


def _overlay_lines(overlays: list[dict], names: dict[str, str]) -> list[str]:
    """One plain line per shared-circle overlay: whose planet lands in whose
    house-of-X. The planet is translated to its plain friendship role."""
    role = {"Moon": "emotional support", "Mercury": "communication",
            "Sun": "shared purpose", "Jupiter": "growth and encouragement"}
    out = []
    for o in overlays:
        frm, to = names.get(o.get("from"), "one"), names.get(o.get("to"), "the other")
        r = role.get(o.get("planet"), "connection")
        out.append(f"{frm} brings {r} into {to}'s world of {o.get('theme')}.")
    return out


def _build_user_prompt(facts: dict) -> str:
    """The user message: the friendship signals (label + plain valence + meaning
    + any raw categories) and the shared-circle overlays. No score anywhere."""
    signals = (facts.get("core_signals") or []) + (facts.get("secondary_signals") or [])
    lines = ["THE SIGNALS (write one '### <label>' section each, in THIS order, "
             "using the exact label):\n"]
    for s in signals:
        lines.append(f"\n- {s.get('label')}")
        lines.append(f"  how it reads: {_VALENCE_WORD.get(s.get('valence'), s.get('valence'))}")
        if s.get("meaning"):
            lines.append(f"  meaning: {s['meaning']}")
        if s.get("ganas"):
            g0, g1 = s["ganas"][0], s["ganas"][1]
            lines.append(f"  temperament styles (old symbolic labels -- do not quote): "
                         f"{_GANA_GLOSS.get(g0, g0)} and {_GANA_GLOSS.get(g1, g1)}")
    names = _names(facts.get("people") or {})
    overlays = (facts.get("overlays") or {}).get("signals") or facts.get("overlay_signals") or []
    ol = _overlay_lines(overlays, names)
    if ol:
        lines.append("\nSHARED-CIRCLE NOTES (write a '### Shared circles' section):")
        lines.extend("- " + x for x in ol)
    return "\n".join(lines)


def llm_friendship_reading(facts: dict, *, llm=None,
                           model: str = FRIENDSHIP_READING_MODEL) -> dict:
    """Build the plain-English, number-free friendship reading.

    `llm` is injectable (system, user, *, model, reasoning_effort) -> (text,
    usage), defaulting to the live OpenAI call. Raises ValueError if there are
    no signals to read or the model returns nothing parseable -- the CALLER
    (web.service) catches and falls back to the deterministic view.

    Each signal section is ENRICHED with its valence so the UI can show a chip
    WITHOUT the LLM emitting a rating. Returns
    {sections: [{title, body, valence?}], model: str}.
    """
    signals = (facts.get("core_signals") or []) + (facts.get("secondary_signals") or [])
    if not signals:
        raise ValueError("no friendship signals to read")
    user = _build_user_prompt(facts)
    # The live default path gets the long, single-attempt timeout; an injected
    # test `llm` keeps the plain contract (no timeout kwarg), so stubs are
    # unaffected.
    if llm is not None:
        content, _usage = llm(FRIENDSHIP_READING_SYSTEM, user, model=model,
                              reasoning_effort="low")
    else:
        content, _usage = _default_llm(FRIENDSHIP_READING_SYSTEM, user, model=model,
                                       reasoning_effort="low",
                                       timeout=FRIENDSHIP_READING_TIMEOUT,
                                       max_retries=0)
    sections = parse_reading_sections(content)
    if not sections:
        raise ValueError("friendship reading LLM returned no parseable sections")

    by_label = {str(s.get("label", "")).lower(): s for s in signals}
    for sec in sections:
        s = by_label.get((sec.get("title") or "").strip().lower())
        if s:
            sec["valence"] = s.get("valence")
    return {"sections": sections, "model": model}
