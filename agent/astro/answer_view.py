"""
Astro Agent -- USER-FACING ANSWER VIEW.

PATH B. Splits the one thing `pipeline._render` was doing into two, because it
was written as a lab renderer and is now what a person reads.

THE SPLIT
---------
  LOG surface  -- everything: verse ids, silent_on, gate stats, payload sizes,
                  timings, the interpreter's raw JSON. Goes to qa_capture.
  USER surface -- this module: what the chart says, in words a person who has
                  never read BPHS can follow.

Evidence this was needed (live run, S129): the user saw six lines of
`Not addressed: Whether the 10th lord is exalted... Combinations depending on
Atmakaraka, Amatyakaraka, Karakamsa/Arudha or divisional dignities
(ch40_s001-ch40_s015)...` appended to their career answer. Every word of that
is real and useful -- to us. To them it is noise that buries the answer.

WHAT THIS MODULE DOES, AND DELIBERATELY DOES NOT DO
---------------------------------------------------
DOES: drop internal diagnostics from the user's view, turn verse ids into a
human source line naming the chapter, normalise the classical third person
("the native") into second person, and append the capability gate's plain
decline notes.

DOES NOT: rewrite, soften, summarise or re-order the claims themselves. The
claim text is the Interpreter's, cited and gate-checked; paraphrasing it here
would put unverified words in front of the user with no citation behind them --
the exact failure the whole architecture exists to prevent. Jargon INSIDE a
claim is fixed in the interpreter's own voice instructions, upstream, not by
regex here. The only text transform permitted below is the pronoun swap, which
changes who a sentence is addressed to and nothing about what it asserts.

Python 3.11.
"""
from __future__ import annotations

import json
import os
import re
from typing import Iterable, Optional

__all__ = ["ANSWER_VIEW_VERSION", "render_user_answer", "source_line"]

ANSWER_VIEW_VERSION = "answer-view-1.0"

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_CHAPTER_INDEX_PATH = os.path.join(_REPO_ROOT, "data", "chapter_index_bphs.json")

_BOOK_LABEL = "Brihat Parashara Hora Shastra"

# Classical third person -> second person. ORDER MATTERS: longest first, so
# "the native's" is consumed before "the native".
#
# SCOPE GUARD: this list is deliberately tiny and covers only forms that are
# unambiguously the chart-owner. It does NOT touch "one will", which can be a
# genuine generic in a verse paraphrase, and it never rewrites a noun that
# might name a third party the question was about (a child, a spouse) -- those
# read correctly in the third person and swapping them would be wrong.
#
# VERB AGREEMENT (S136, live defect). The bare ("the native", "you") rule at the
# end of this table produces "you becomes like a king" -- observed shipping to a
# user in diagnostics/qa_capture/20260918T183853Z.md. "the native" is a THIRD
# PERSON SINGULAR subject, so any verb agreeing with it disagrees with "you".
#
# WHY THIS IS A LIST AND NOT A GENERAL RULE. De-inflecting an English third
# person singular verb is genuinely ambiguous from the surface form alone:
# "rises" -> "rise" but "passes" -> "pass", and both end "-ses"; "goes" -> "go"
# but "rises" -> "rise", and both end "-es". Separating them needs a lexicon,
# which this module has no business carrying. So the entries below are the
# forms actually OBSERVED in a capture, never guessed -- per the project's
# evidence-first rule (Working Style #19: never set tuning from hand-picked
# samples). `residual_third_person_verbs()` records what the bare rule swallowed
# so the next entry is added from a real capture, not from imagination.
_PRONOUN_SWAPS: tuple[tuple[str, str], ...] = (
    ("the native's", "your"),
    ("the native is", "you are"),
    ("the native will be", "you will be"),
    ("the native will", "you will"),
    ("the native has", "you have"),
    ("the native does", "you do"),
    ("the native becomes", "you become"),   # observed live, S136
    ("the native", "you"),
    ("the subject's", "your"),
    ("the subject", "you"),
)

# Anything the BARE rule had to handle, i.e. "the native" followed by a word we
# have no explicit mapping for. A verb here is a latent agreement bug; a noun or
# preposition is fine. DIAGNOSTIC ONLY -- never gates or alters output.
_RESIDUAL_BARE_NATIVE_RE = re.compile(r"\bthe native\s+(\w+)", re.IGNORECASE)


def residual_third_person_verbs(text: str) -> list[str]:
    """Words the bare "the native" -> "you" rule will swap in front of.

    Read this off a real capture to decide which entry `_PRONOUN_SWAPS` needs
    next. Returns [] once every occurrence is covered by an explicit mapping.
    """
    covered = {src.split()[-1].lower()
               for src, _ in _PRONOUN_SWAPS
               if src.lower().startswith("the native ")}
    return [w for w in _RESIDUAL_BARE_NATIVE_RE.findall(text or "")
            if w.lower() not in covered]

# Principled remedy decline (a deliberate product stance, not a gap). Shown when
# the planner flags out_of_scope_kind == "remedy".
REMEDY_DECLINE_HEAD = (
    "We read your chart and your timing honestly — but we don't prescribe "
    "gemstones, mantras or paid remedies. That's a deliberate choice, not a gap: "
    "there's no honest evidence those 'fixes' do anything beyond belief, and we "
    "won't sell you one. What we'll always do is show you clearly what your chart "
    "is pointing to, so you can act on it yourself."
)

_CITATION_RE = re.compile(r"\s*\[[A-Za-z0-9_.\-]+\]")

_chapter_titles: Optional[dict[str, str]] = None


def _load_chapter_titles() -> dict[str, str]:
    """unit key -> human chapter label, for BOTH the full and stripped id forms.

    `payload_builder` hands the interpreter a stripped id (`ch34_s011`) when
    that stem is unique across books, and the full one (`bphs1_ch34_s011`)
    when it is not, so both spellings must resolve here or a real citation
    silently loses its chapter name.
    """
    global _chapter_titles
    if _chapter_titles is not None:
        return _chapter_titles

    titles: dict[str, str] = {}
    try:
        with open(_CHAPTER_INDEX_PATH, encoding="utf-8") as fh:
            index = json.load(fh)
        units = index.get("units") or []
    except (OSError, ValueError, AttributeError):
        _chapter_titles = {}
        return _chapter_titles

    stems: dict[str, int] = {}
    for u in units:
        uid = u.get("unit_id") or ""
        stem = re.sub(r"^bphs\d+_", "", uid)
        stems[stem] = stems.get(stem, 0) + 1

    for u in units:
        uid = u.get("unit_id") or ""
        label = _usable_title(u.get("title_clean") or u.get("title_raw") or "")
        stem = re.sub(r"^bphs\d+_", "", uid)
        num = re.match(r"ch(\d+)$", stem)
        pretty = f"ch. {num.group(1)}" if num else stem.replace("_", " ")
        if label:
            pretty = f"{pretty} — {label}"
        titles[uid] = pretty
        if stems.get(stem) == 1:
            titles[stem] = pretty

    _chapter_titles = titles
    return titles


# THRESHOLD: chapter-title usability.
#   JUSTIFICATION -- `title_raw` is OCR'd from a chapter heading and 20 of the
#   100 units carry a run-on sentence instead, where the heading was missed and
#   body text was captured (measured 2026-09-12: e.g. bphs1_ch39's title_raw is
#   "and endowed with ncgligible wealth. One born with Vosi yoga will be
#   skilful..."). Real headings in this index run 11-44 chars ("The Creation",
#   "Yoga Karakas", "Effects Of The Bhava Lords"); the 20 broken ones are 65-120
#   and all contain mid-string sentence punctuation. 60 chars sits clear of both
#   populations rather than between them, and the punctuation test catches the
#   one broken title under 60 ("due to Nabhasa yogas etc. be also known...").
#   `title_clean` is empty for every unit today, so `title_raw` is the only
#   source; do not "fix" that by dropping the fallback.
#   SCOPE GUARD -- display only. A rejected title costs the reader the chapter
#   NAME, never the chapter NUMBER, and never affects retrieval, citation or
#   the claim itself. Failing to "ch. 39" is correct behaviour, not degradation.
#   TUNING NOTE -- re-measure against the index if the chapter index is ever
#   rebuilt; if a future ingestion populates `title_clean` properly, this guard
#   should go quiet on its own rather than being deleted.
_MAX_TITLE_CHARS = 60
_SENTENCE_PUNCT_RE = re.compile(r"[.;:]\s")


def _usable_title(raw: str) -> str:
    """Return the heading if it looks like a heading, else "" (number only)."""
    t = (raw or "").strip()
    if not t or len(t) > _MAX_TITLE_CHARS or _SENTENCE_PUNCT_RE.search(t):
        return ""
    return t


def _unit_of(segment_id: str) -> str:
    """`ch34_s011` -> `ch34`; `bphs1_ch34_s011` -> `bphs1_ch34`."""
    return re.sub(r"_s\d+$", "", segment_id or "")


def source_line(cited_ids: Iterable[str]) -> str:
    """One human source line for every chapter the answer drew on.

    Verse-level ids mean nothing to a reader and a list of twelve of them means
    less than nothing, so this collapses to unique chapters, in first-cited
    order.
    """
    titles = _load_chapter_titles()
    seen: list[str] = []
    for sid in cited_ids or []:
        unit = _unit_of(sid)
        label = titles.get(unit) or unit
        if label and label not in seen:
            seen.append(label)
    if not seen:
        return ""
    return f"Source: {_BOOK_LABEL} — " + "; ".join(seen)


def _to_second_person(text: str) -> str:
    """Swap the classical third person for direct address, case-insensitively,
    preserving sentence-initial capitalisation."""
    out = text
    for src, dst in _PRONOUN_SWAPS:
        out = re.sub(re.escape(src), dst, out, flags=re.IGNORECASE)
    # Re-capitalise anything now starting a sentence.
    out = re.sub(r"(^|(?<=[.!?]\s))([a-z])", lambda m: m.group(1) + m.group(2).upper(), out)
    return out


def render_user_answer(result: dict) -> str:
    """Turn a pipeline result into what the user reads.

    Args:
        result: the dict from pipeline.answer_question.

    Returns:
        Plain markdown. Never raises -- on any internal problem it falls back
        to the pipeline's own `answer` string, because showing the lab
        rendering beats showing nothing.
    """
    try:
        # EXPERT MODE (S141): the interpreter already wrote the finished, plain,
        # citation-free answer for the reader. Pass it through -- no claim
        # rendering, no source line. Strip any stray [id] just in case.
        if result.get("expert_mode"):
            return _CITATION_RE.sub("", str(result.get("answer") or "")).strip()

        kept = result.get("kept_claims") or []
        declines = [m for _, m in (result.get("declined") or [])]

        # Stage 5b (S131). When the composer ran and produced blocks, IT is
        # the user surface: it has already ordered the claims and written
        # them in plain English, and its output passed the invented-fact
        # check in `composer._verify`. The S129b no-rewrite rule still binds
        # THIS module -- nothing below rewrites anything; the rewriting is
        # the composer's, mechanically checked, not ours.
        composed = result.get("composed") or {}
        if composed.get("composed") and composed.get("blocks"):
            from agent.astro import composer as _composer

            body = _composer.render(composed)
            if body.strip():
                cited_ids: list[str] = []
                for b in composed["blocks"]:
                    for sid in (b.get("segment_ids") or []):
                        if sid not in cited_ids:
                            cited_ids.append(sid)
                parts = [body] + declines
                src = source_line(cited_ids)
                if src:
                    parts.append(f"*{src}*")
                return "\n\n".join(parts)

        if not kept:
            # Nothing survived. Say so once, plainly, then the specific
            # capability limits. The per-verse reasons stay in the log.
            #
            # TWO DIFFERENT SILENCES, TWO DIFFERENT SENTENCES (S136). The
            # default wording blames the CORPUS ("nothing in the verses
            # addresses it"), which is right when the claims were dropped or
            # the doctrine does not reach this chart -- and WRONG for a
            # question the planner declined as out of scope, where the honest
            # reason is that it is not a question about the person's life at
            # all (a methodology question, a medical one). Telling a user the
            # book is silent invites them to rephrase and try again, which is
            # both a bad experience and, for methodology questions, exactly the
            # retry the out-of-scope rule exists to refuse (KNOWN_PATTERNS
            # P-030). Keyed off the pipeline's own refusal reason, never on
            # words in the question.
            #
            # THIRD SILENCE (S157, LIVE FINDING #2). An over-ceiling refusal is an
            # OVER-supply problem -- too much doctrine to fit one interpreter call
            # -- the OPPOSITE of "nothing addresses it". Rendering it with the
            # corpus-silent wording is the P-030 false silence a broad question hit
            # live. Keyed on the pipeline's STRUCTURED refused_at, never on the
            # technical refusal_reason text. Doubles as the interim fixed "narrow
            # it" nudge until domain fan-out (the breadth build) lands.
            if result.get("out_of_scope_kind") == "remedy":
                # Principled stance, not a limitation: keyed on the planner's
                # structured flag, never on words in the question.
                head = REMEDY_DECLINE_HEAD
            elif (result.get("trace") or {}).get("refused_at") == "payload_ceiling":
                head = ("Your question touches too many areas of the chart to "
                        "answer reliably in one go. Narrow it to a single focus "
                        "-- for example career, relationships, health, money or "
                        "timing -- and ask again, and I'll give you a fuller "
                        "reading of that area.")
            elif ((result.get("trace") or {}).get("refused_at") == "out_of_scope"
                  or str(result.get("reason") or "").strip().lower() == "out of scope"):
                head = ("That isn't something I can read from your chart. I "
                        "answer questions about your life and what the "
                        "classical texts say about your placements -- not how "
                        "the readings themselves are worked out, and not "
                        "medical, legal or financial advice.")
            else:
                head = ("I can't answer this from your chart and the classical "
                        "text I have. Nothing in the verses that apply to your "
                        "placements addresses it directly.")
            return "\n\n".join([head] + declines) if declines else head

        cited: list[str] = []
        lines: list[str] = []
        for c in kept:
            statement = _CITATION_RE.sub("", str(c.get("statement") or "")).strip()
            if not statement:
                continue
            lines.append(f"- {_to_second_person(statement)}")
            for sid in (c.get("segment_ids") or []):
                if sid not in cited:
                    cited.append(sid)

        if not lines:
            return result.get("answer") or ""

        parts = ["\n".join(lines)]
        parts += declines
        src = source_line(cited)
        if src:
            parts.append(f"*{src}*")
        return "\n\n".join(parts)

    except Exception:  # noqa: BLE001 -- presentation must never lose the answer
        return result.get("answer") or ""
