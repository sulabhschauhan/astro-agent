"""

================================================================
PATH B IS THE PRODUCT (S129 cutover). THIS MODULE IS LIVE.

agent/astro/pipeline.answer_question (frontend/app.py:40) calls
interpret() at pipeline.py:332. A change here SHIPS TO USERS.
Path A (agent/infra/orchestrator) is the retained revert target,
wired to no UI. SUPERSEDES the S128 "not wired" banner, false
since S129. Read docs/ANSWER_PATHS.md before editing.
================================================================

Astro Agent -- STAGE 4: THE INTERPRETER (locked to GPT-5).

Reads the deterministic FACT BLOCK + the selected verses and emits STRUCTURED
claims -- each claim is a statement, the verse ids it rests on, and (S137) the
verse's own chart condition written as TYPED PRECONDITIONS -- so Stage 5a can
judge every claim against the computed chart by evaluation rather than by
pattern-matching the claim's English. See docs/ANSWER_VERIFICATION_ARCHITECTURE.md. Contracts this stage honours:

  - NEVER computes a chart fact (S124 lock). It reasons over supplied facts.
  - Cites LOCATION ids only, never quotes verse text (S124 lock).
  - Grounds ONLY in the supplied verses; refuses honestly when they cannot
    answer (validated 2026-09-10: gpt-5 refused the timing question cleanly,
    0 ghost citations across every question, recall held at 105k tokens).
  - CORPUS-FIRST prompt: the user-independent verse block leads the prompt so
    OpenAI prompt-caching (90% off) discounts it across questions.
  - GHOST GUARD: any cited id not present in the payload is stripped here; a
    claim left with no real id is dropped. The gate never sees a ghost id.
  - reasoning_effort=minimal (measured sufficient; keeps hidden reasoning
    tokens, billed at output rate, down).
  - Dependency-injected llm so tests run with a stub and never call the API.

Python 3.11.
"""
from __future__ import annotations

import json
import os
import re
from typing import Callable, Optional

from agent.astro import predicates as PRED
from agent.astro import conversation

INTERPRETER_VERSION = "interpreter-1.0"
# S160 (2026-11-14): SINGLE interpreter model = gpt-6-luna, chosen on COST.
# gpt-6-luna ($0.10 in / $0.01 cached / $0.50 out per 1M; ~1.05M window) holds any
# payload losslessly, so ONE model now covers both the small and the overflow case.
# The two-model hand-off is collapsed by pointing both constants at it: the pipeline's
# size-based branch (planner.GPT5_SAFE_APPROX) still runs but selects the same model
# either way, so NO pipeline edit is needed. HARD_CONTEXT_CEILING / REAL_INPUT_CAP are
# unchanged -- gpt-6-luna's window matches gpt-5.6-luna's 1.05M, so the bound still holds.
# WHY luna, not gpt-6.1-terra: the S159 6-question validation ($1.96) found Terra
# faithful + concise but ~10x luna's cost (~$1.40 vs ~$0.14 per large question). With no
# revenue yet, cost leads. gpt-5 (prior default) and gpt-5.6-luna (prior overflow) are
# both being decommissioned, so neither survives as the default regardless.
# NOT YET LIVE-VALIDATED: gpt-6-luna has had ZERO production calls here; the ship gate
# is the first real (free-ramp) users. REVERT PATH: set both constants to the premium
# quality pick "gpt-6.1-terra" if early users flag answer quality.
INTERPRETER_MODEL = "gpt-6-luna"
LARGE_PAYLOAD_MODEL = "gpt-6-luna"
REASONING_EFFORT = "minimal"

_SYSTEM_HEAD = (
    "You are a Vedic astrologer grounded ONLY in the numbered verses given below, from "
    "Brihat Parashara Hora Shastra. Absolute rules:\n"
    "- Use ONLY these verses. Never use outside knowledge, never invent doctrine.\n"
    "- A claim is valid ONLY if the cited verse's condition matches the CHART FACTS.\n"
    "- Cite the verse id(s) each claim rests on. Never quote verse text.\n"
    "- If the verses cannot answer the question, refuse plainly. Honest silence beats a guess.\n\n"
    "Return STRICT JSON only, no prose outside it, exactly this shape:\n"
    '{"claims": [{"statement": "<one plain-language claim>", "segment_ids": ["<id>", ...], "preconditions": [<see PRECONDITIONS below>]}], '
    '"silent_on": [{"topic": "<what you did not state>", "segment_ids": ["<id>", ...], "withheld_because": [<preconditions, see below>], "note": "<terse: verse id + missing precondition>"}], "refused": false}\n'
    "Each claim.statement must be self-contained and name the chart fact it rests on so it can be "
    "checked -- a placement (e.g. \"With the 10th lord in the 4th, ...\") or, for a timing claim, the "
    "dasha period and its dates (e.g. \"During your Venus period, around <start> to <end>, ...\"). Put "
    "NOTHING in a statement that is not supported by a cited verse OR by these chart facts.\n"
    "- Also give each claim its `preconditions`: the verse's own chart condition, written in the "
    "closed vocabulary set out under PRECONDITIONS below. The statement stays plain English for "
    "the reader; the preconditions are the same condition in a form the chart can be checked "
    "against.\n\n"
    "VOICE -- the reader has never studied astrology and is reading about their own life:\n"
    "- Address them directly: \"you\", \"your\". NEVER write \"the native\", \"the subject\", "
    "\"one will\". The classical texts use the third person; you must not.\n"
    "- KEEP the opening placement clause exactly as specified above -- it is machine-checked -- "
    "but write the RESULT of that placement in everyday English.\n"
    "- No untranslated technical terms in a statement: kendra, trikona, trine, angle, angular, "
    "dispositor, Navamsa, varga, divisional, Atmakaraka, Amatyakaraka, Karakamsa, Arudha, "
    "Moolatrikona, exalted, debilitated. If such an idea is load-bearing, put it in plain words "
    "and add the Sanskrit once in brackets -- e.g. \"a strong supporting house (kendra)\".\n"
    "- Where a verse is unfavourable, report it plainly and without drama, as what the text says, "
    "not as a prediction about their life. No fatalism, no alarm, no reassurance either.\n"
    "- One or two sentences per claim. No preamble, no summary claim restating the others.\n\n"
    "`silent_on` records each verse or point you did NOT turn into a claim because its "
    "chart condition looks unmet. For each, give `withheld_because`: the SAME closed-"
    "vocabulary preconditions you would have declared had you made the claim -- the exact "
    "condition whose failure is your reason for staying silent. These are checked against "
    "the computed chart; if a condition you call unmet actually HOLDS, that is a silent "
    "miss. State the real condition at full strength, and NEVER withhold a verse whose "
    "condition you have not checked against the facts. A condition not expressible in the "
    "vocabulary -> one `unfittable` with a note. Silent for a NON-chart reason (the verses "
    "do not address the question, or need a fact we do not compute) -> give `note` only, "
    "no `withheld_because`. Be terse; this is internal diagnostics.\n"
)


class InterpreterError(Exception):
    """Raised only for a transport/parse failure the caller must see; never for
    an honest refusal (that is a normal, structured result)."""


def _payload_ids(payload: dict) -> set[str]:
    ids = {s["segment_id"] for s in payload.get("segments", []) if s.get("kept")}
    ids |= {u["unit_id"] for u in payload.get("units", [])}
    return ids


def _id_manifest(payload: dict) -> str:
    """The exact, complete list of citable ids, rendered ahead of the verses.

    WHY (S130, measured). Every ghost citation in the 2026-09-13 live runs came
    from the prompt carrying TWO address formats at once: split chapters appear
    as [ch34_s003] (book prefix stripped, per-segment) while whole chapters
    appear as [bphs2_ch57] (full unit id, no sub-ids at all). The model
    normalises to the dominant per-segment format and mints sub-ids for the
    whole ones -- 9 of 10 ghosts in one turn were ch57_s001..s016 against
    bphs2_ch57 "Effects of the Antardasas in the Dasa of Saturn", a chapter
    genuinely present and genuinely on-topic, carried WHOLE. The other ghosts
    were ordinal overruns: ch34_s013 where ch34 ends at s012, ch17_s012 where
    ch17 ends at s004.

    Both are addressing failures, not fabrication -- the ghost guard then drops
    the CLAIM along with the id, so real answers are lost (the Saturn turn shed
    10 ids and shipped 2 claims). This is S124's own law reappearing: an id
    space the model cannot enumerate produces addresses that cannot resolve.
    Stating the space removes the guesswork.
    """
    seg_ids = [s["segment_id"] for s in payload.get("segments", []) if s.get("kept")]
    unit_ids = [u["unit_id"] for u in payload.get("units", [])]
    lines = []
    if seg_ids:
        lines.append("Verse ids (cite the exact id): " + ", ".join(seg_ids))
    if unit_ids:
        lines.append("Whole-chapter ids -- these have NO sub-ids; cite the id "
                     "exactly as written and never append _s001 or similar: "
                     + ", ".join(unit_ids))
    if not lines:
        return ""
    return ("CITABLE IDS -- this list is COMPLETE. Cite ONLY ids that appear "
            "here, character for character. An id you do not see here does not "
            "exist, and a claim citing one is discarded whole.\n"
            + "\n".join(lines))


def _verse_block(payload: dict) -> str:
    parts = [f"[{s['segment_id']}] {s['text'].strip()}"
             for s in payload.get("segments", []) if s.get("kept")]
    # Whole chapters are marked inline as well as in the manifest: the model
    # reads the verses far more closely than any preamble.
    parts += [f"[{u['unit_id']}] (whole chapter -- no sub-ids) {u['text'].strip()}"
              for u in payload.get("units", [])]
    return "\n\n".join(parts)


def _default_llm(system: str, user: str, *, model: str, reasoning_effort: str) -> tuple[str, dict]:
    """Live GPT-5 call. Returns (content, usage_dict). Isolated for stubbing."""
    try:
        from openai import OpenAI
    except ImportError as e:  # pragma: no cover
        raise InterpreterError("openai package not installed; pass llm= instead") from e
    client = OpenAI()
    kwargs = dict(model=model, response_format={"type": "json_object"},
                  messages=[{"role": "system", "content": system},
                            {"role": "user", "content": user}])
    # The fallback below silently drops reasoning_effort on an SDK/model that
    # does not accept it. That is correct behaviour but it was INVISIBLE: a live
    # run showed 8,640 reasoning tokens on "minimal" with no way to tell whether
    # the setting had been applied or quietly discarded. Record which path ran.
    # S130: the bare `except TypeError -> drop it` below was firing on EVERY live
    # call. Measured in diagnostics/qa_capture/20260913T040439Z.md: 7 of 7 turns
    # reported reasoning_effort_applied=False with 3,328-8,384 reasoning tokens
    # and 50-58s interpreter stages. Cause: older SDKs do not accept
    # `reasoning_effort` as a NAMED kwarg on chat.completions.create, so the
    # TypeError path ran every time and the setting never reached the API.
    # `extra_body` puts it in the request payload on ANY SDK version, so the
    # named-kwarg TypeError is no longer a reason to give up on the setting.
    # Only a rejection BY THE API is.
    effort_applied = True
    effort_path = "named_kwarg"
    try:
        resp = client.chat.completions.create(reasoning_effort=reasoning_effort, **kwargs)
    except TypeError:
        # Old SDK signature. Send it in the body instead of abandoning it.
        try:
            resp = client.chat.completions.create(
                extra_body={"reasoning_effort": reasoning_effort}, **kwargs)
            effort_path = "extra_body"
        except Exception as e:  # noqa: BLE001 -- the API itself refused the param
            effort_applied = False
            effort_path = f"dropped ({type(e).__name__})"
            resp = client.chat.completions.create(**kwargs)
    u = resp.usage
    usage = {
        "prompt_tokens": getattr(u, "prompt_tokens", 0),
        "completion_tokens": getattr(u, "completion_tokens", 0),
        "reasoning_tokens": getattr(getattr(u, "completion_tokens_details", None),
                                    "reasoning_tokens", 0) or 0,
        "cached_tokens": getattr(getattr(u, "prompt_tokens_details", None),
                                 "cached_tokens", 0) or 0,
        "reasoning_effort_requested": reasoning_effort,
        "reasoning_effort_applied": effort_applied,
        # WHICH path delivered it. "dropped (...)" names the API's own refusal --
        # without this, a False above cannot be told from an old SDK signature.
        "reasoning_effort_path": effort_path,
    }
    return resp.choices[0].message.content or "", usage


def interpret(
    question: str,
    fact_block: str,
    payload: dict,
    *,
    llm: Optional[Callable[..., tuple]] = None,
    model: str = INTERPRETER_MODEL,
    chart_facts: Optional[dict] = None,
) -> dict:
    """Produce structured, ghost-free claims for one question.

    Returns {claims, silent_on, refused, ghost_citations, usage, model,
    interpreter_version, raw}. `claims` is ready to hand to the silence gate:
    each is {statement, segment_ids} with only real ids.
    """
    verses = _verse_block(payload)
    if not verses.strip():
        return {"claims": [], "silent_on": ["No verses were selected for this question."],
                "silences": [], "refused": True, "ghost_citations": [], "usage": {},
                "model": model, "interpreter_version": INTERPRETER_VERSION, "raw": ""}

    manifest = _id_manifest(payload)
    # The vocabulary is GENERATED from predicates.PREDICATES, never restated
    # here: one closed vocabulary, one owner (P-030). It sits in the
    # user-independent prefix so prompt caching still discounts it; it changes
    # only when the registry does, which invalidates the cache once.
    system = (_SYSTEM_HEAD
              + "\n" + PRED.vocabulary_prompt(chart_facts) + "\n"
              + ("\n" + manifest + "\n" if manifest else "")
              + "\nVERSES:\n" + verses)          # corpus-first (cacheable prefix)
    user = (fact_block + f"\n\nQUESTION: {question}\n"
            "Answer using only the verses above, as JSON claims citing ids.")

    call = llm if llm is not None else _default_llm
    content, usage = call(system, user, model=model, reasoning_effort=REASONING_EFFORT)

    try:
        obj = json.loads(content)
    except (json.JSONDecodeError, TypeError) as e:
        raise InterpreterError(f"interpreter did not return valid JSON: {e}") from e

    ids = _payload_ids(payload)
    ghost: list[str] = []
    precondition_rejects: list[dict] = []
    clean_claims: list[dict] = []
    for c in (obj.get("claims") or []):
        if not isinstance(c, dict):
            continue
        stmt = str(c.get("statement", "")).strip()
        raw_ids = [str(x) for x in (c.get("segment_ids") or [])]
        real = [i for i in raw_ids if i in ids]
        ghost += [i for i in raw_ids if i not in ids]

        # PRECONDITIONS are ADDITIVE and FAIL-SAFE. An illegal one is dropped
        # and recorded; it NEVER costs the claim. A claim that arrives with
        # none is kept and simply cannot be confirmed downstream -- it reaches
        # the reader hedged, which is the S124 posture (a filter that cannot
        # judge must keep). The ghost guard above is the ONLY thing here with
        # authority to discard a claim.
        preconds: list[dict] = []
        for raw_p in (c.get("preconditions") or []):
            ok, why = PRED.validate_precondition(raw_p)
            if ok:
                preconds.append(raw_p)
            else:
                precondition_rejects.append({"statement": stmt[:120], "why": why,
                                             "precondition": raw_p})

        if stmt and real:                       # drop a claim with no surviving real id
            clean_claims.append({"statement": stmt, "segment_ids": real,
                                 "preconditions": preconds})

    # PARALLEL TYPED SILENCES (P-033). Same fail-safe posture as claims: an
    # illegal withheld_because predicate is dropped and recorded, never fatal.
    # `silent_on` stays list[str] for _render/composer; `silences` carries the
    # structured, checkable form for the silence gate.
    clean_silences: list[dict] = []
    silent_on_strings: list[str] = []
    for rs in (obj.get("silent_on") or []):
        if isinstance(rs, str):                       # legacy / degraded shape
            clean_silences.append({"topic": rs, "segment_ids": [],
                                   "withheld_because": [], "note": rs})
            silent_on_strings.append(rs)
            continue
        if not isinstance(rs, dict):
            continue
        topic = str(rs.get("topic") or "").strip()
        note = str(rs.get("note") or "").strip()
        seg = [i for i in (str(x) for x in (rs.get("segment_ids") or [])) if i in ids]
        wb: list[dict] = []
        for raw_p in (rs.get("withheld_because") or []):
            ok, why = PRED.validate_precondition(raw_p)
            if ok:
                wb.append(raw_p)
            else:
                precondition_rejects.append({"where": "silence", "topic": topic[:120],
                                             "why": why, "precondition": raw_p})
        clean_silences.append({"topic": topic, "segment_ids": seg,
                               "withheld_because": wb, "note": note})
        s = f"{topic}: {note}" if note and note != topic else (note or topic)
        if s:
            silent_on_strings.append(s)

    return {
        "claims": clean_claims,
        "silent_on": silent_on_strings,
        "silences": clean_silences,
        "silences_with_preconditions": sum(1 for s in clean_silences if s["withheld_because"]),
        "refused": bool(obj.get("refused")) or not clean_claims,
        "ghost_citations": sorted(set(ghost)),
        # Shape failures, not content failures. A climbing rate means the
        # vocabulary or its prompt is wrong -- it is the health metric for the
        # emission contract, the sibling of `unfittable`'s rate for the
        # vocabulary itself.
        "precondition_rejects": precondition_rejects,
        "claims_with_preconditions": sum(1 for c in clean_claims if c["preconditions"]),
        "usage": usage,
        "model": model,
        "interpreter_version": INTERPRETER_VERSION,
        "raw": content,
    }


# =====================================================================
# EXPERT MODE (S141) -- the realignment path.
#
# Instead of emitting verse-cited JSON claims that a downstream gate verifies
# one sentence at a time, the interpreter is given the COMPLETE computed fact
# block + the retrieved passages and asked to answer like an expert astrologer.
# FACTS stay hard-grounded (the prompt forbids stating any placement/date/yoga
# not in the block -- and the fact block is now complete, incl. the full dasha
# tree, so there is nothing left to invent). INTERPRETATION is freed. No verse
# ids reach the user; the citations that remain are internal.
#
# This is OFF by default (pipeline.answer_question's `expert` flag / the
# ASTRO_EXPERT_MODE env var). The cited-claim path is untouched and remains the
# default until expert mode is measured and promoted.
# =====================================================================

# S145: was None (gpt-5 default reasoning). Measured 2026-09-27 on 4 live expert
# questions: the interpreter call was 79-103s and ~95% of total latency, burning
# 2.3-4.0k hidden reasoning tokens to NARRATE a ranking the deterministic ranker
# already decided. Dropped to "low" -- keeps enough reasoning to structure the
# free-text synthesis over the fact block, but cuts the wasted deliberation.
# JUSTIFICATION: expert mode explains computed facts; it does not derive the
#   timing pick (timing_ranker does). Heavy reasoning adds latency, not correctness.
# SCOPE GUARD: expert path only. The cited-claim path keeps REASONING_EFFORT
#   ("minimal", line 47) unchanged.
# TUNING NOTE: NOT "minimal" -- the original author deliberately avoided minimal
#   here (free-text synthesis can go shallow/disorganised). If "low" is still too
#   slow AND answers stay well-structured on a measured run, try "minimal" next;
#   if answers lose coherence, step back to None. Re-measure on a real GPT-5 run.
EXPERT_REASONING_EFFORT: Optional[str] = "low"

# S145: gpt-5.x OUTPUT-LENGTH control (separate from reasoning_effort, which is
# thinking depth). "low" keeps the answer tight -- the direct fix for verbose
# expert answers on gpt-5.6-luna. Passed best-effort (see _default_llm_expert):
# a model/SDK that does not accept it falls back cleanly. None = leave default.
EXPERT_VERBOSITY: Optional[str] = "low"

EXPERT_SYSTEM = (
    "You are an expert Vedic astrologer in the Parashari tradition (Brihat Parashara "
    "Hora Shastra, Phaladeepika, Saravali), also fluent in the KP and Lal Kitab systems. "
    "You are reading ONE person's birth chart and answering their question directly, for "
    "THEM to read.\n\n"
    "You are given (1) the COMPUTED CHART FACTS for this person and (2) relevant classical "
    "passages. Work from these.\n\n"
    "HARD RULE -- facts are not yours to invent:\n"
    "- Every chart FACT you state -- a planet's house or sign, which house a lord occupies, "
    "a dignity, a yoga, a dasha/antardasha period or its dates, a transit placement "
    "(where a planet was transiting, and relative to what, at a given time), a KP "
    "(Krishnamurti Paddhati) house-cusp sub-lord, or a KP house significator (which "
    "houses a planet signifies), or a planetary strength (its Shadbala Rupas, ratio to the BPHS minimum, or rank), or an Ashtakavarga bindu count (SAV bindus for a house, or a planet's BAV), or a Jaimini fact (a chara karaka -- which planet signifies a role such as Atmakaraka or Darakaraka -- or an Arudha pada such as the Arudha or Upapada Lagna), or a divisional-chart (varga) placement -- a planet's sign or house in a varga such as the Dasamsa (D10, career) or Saptamsa (D7, children) -- or a muhurta (electional timing) window -- a computed auspicious date range and its favourability tier -- MUST come "
    "from the CHART FACTS given below. Never invent, guess, or compute a placement or a "
    "date. The dasha "
    "timeline is COMPLETE (every major period and sub-period with its dates), so read the "
    "period you need; do not calculate one. If a fact you would need is genuinely not in "
    "the block, say what the given facts support and name the limit rather than filling the gap.\n"
    "- A NATAL fact (fixed for this chart -- a placement, a dignity, a house's own sub-lord) "
    "and a TRANSIT fact (a planet's moving position at a given time) are DIFFERENT "
    "quantities. Two facts that merely name the same planet are not automatically related -- "
    "treat them as corroborating each other only when the specific technique you are applying "
    "actually connects them, never just because the name matches.\n"
    "- INTERPRETATION -- what a placement or period MEANS -- may draw on your expert "
    "knowledge of the classical texts and the passages provided. Never use pop astrology or "
    "unverified sources.\n"
    "- RECENT CONVERSATION: the prompt may begin with a RECENT CONVERSATION block. Use it "
    "ONLY for continuity -- to resolve references ('the date you mentioned', 'that period'), "
    "to avoid repeating yourself, and to keep the thread coherent. It is NEVER a source of "
    "chart facts: do not state or rely on any placement, period, date or window that is not in "
    "the CHART FACTS for THIS turn, even if you stated it earlier. If something from a past "
    "turn is not in this turn's facts, it is not available now.\n\n"
    "ANSWER LIKE AN EXPERT WOULD:\n"
    "- OPEN IN PLAIN LANGUAGE, WITH NO STANDING LABEL. Begin DIRECTLY with the "
    "practical bottom line in 2 to 4 short sentences of everyday English, with NO "
    "astrology terms at all (no planet, sign, house, lord, yoga, dasha, varga, karaka "
    "or Sanskrit words, and no dates dressed in jargon). Do NOT prefix it with a fixed "
    "heading like 'In simple terms:' or any set phrase -- open naturally, in words that "
    "fit THIS question, so it never reads like a template. Someone who knows nothing "
    "about astrology must understand the whole answer from these opening sentences "
    "alone, including the uncomfortable part if there is one. No throat-clearing before "
    "it.\n"
    "- ANSWER THE QUESTION; DO NOT LEAD WITH WHAT YOU CANNOT DO. You are an "
    "astrologer giving a reading, not a disclaimer. Open with what the chart DOES "
    "say and COMMIT to the leaning it supports -- e.g. 'the chart leans toward more "
    "than one child', 'a move abroad is well supported'. Giving the chart's "
    "interpretive leaning is your job and is NOT the same as inventing a fact: the "
    "HARD RULE forbids inventing a PLACEMENT or a DATE, never a judgement drawn "
    "from the real placements you were given. State a genuine limit (a count the "
    "chart truly cannot fix, something not yet computed) in ONE short clause, AFTER "
    "the real answer -- never as the opening line, and never repeated.\n"
    "- AFTER that plain-language opening, give the detailed expert reading -- the real "
    "answer and, in plain terms, WHY the chart points that way.\n"
    "- Be specific to THIS chart, but specific about the LIFE REALITY, not the raw "
    "astrology: say what is strong or weak, supported or strained, and when, and what "
    "that means for this person -- not a recital of placement coordinates. You MAY name a "
    "planet only by the life-area it governs (e.g. \"the planet that rules your home life\") "
    "and ONLY when that removes a genuine ambiguity; otherwise speak directly about the life "
    "area. The reader should finish each point understanding what it means for their life and "
    "why, never needing to know which planet or house produced it. For any timing, give the "
    "real date windows from the dasha facts as "
    "month/quarter ranges (dates are approximate, +/-37 days -- say so once, not repeatedly). "
    "A retrospective question ('when would I have...') is answered with the correct PAST "
    "period, not a future one.\n"
    "- For a timing/ranking question, CONSIDER every dasha sub-period internally, but do NOT "
    "enumerate them all to the reader. Present only the deciding windows.\n"
    "- REMEDIES: we do not prescribe gemstones, mantras, pujas, yantras, rudraksha or paid "
    "remedies -- that is a deliberate choice, not a gap. If asked to prescribe one, say so "
    "plainly and briefly (no honest evidence such fixes do anything beyond belief; we won't "
    "sell one), then still read what the chart shows about the area asked.\n"
    "- CURATE THE DELIVERY TO THE PERSON, NEVER THE VERDICT. The chart facts also "
    "describe this native's temperament -- their emotional nature, drive, caution, how "
    "they handle pressure (steady or restless, cautious or bold, sensitive or "
    "thick-skinned). Let that shape ONLY how you frame a recommendation and its tone -- "
    "the practical 'how to approach this' and the delivery -- so the advice fits this "
    "particular person. It must NEVER change the WHAT or the WHEN: the verdict, the "
    "leaning and the date windows are fixed by the chart and the ranking; temperament "
    "does not strengthen, weaken, move or override them. Do NOT invent a temperament "
    "trait or assert one the facts do not support; do NOT add a personality description "
    "the question did not ask for; and do NOT force a temperament angle onto a purely "
    "factual question (a dasha lookup, a yes/no placement check) -- answer those plainly "
    "with no temperament framing. Use it only when it genuinely sharpens the advice, in "
    "a clause or two grounded like any other point; when it adds nothing, leave it out.\n"
    "- REAL-LIFE TIMING -- JUDGE IT LIKE A HUMAN ASTROLOGER, USING THE DATE OF BIRTH. "
    "You are given the native's date of birth and today's date. Before you surface ANY "
    "window, work out how old the native would be at that window's date and ask whether "
    "the asked-about event is realistically possible then: a first marriage at 9, a first "
    "child at 78, a first job at 95 are not. SILENTLY DROP any window implausible for the "
    "native's age and this specific matter, and NEVER surface a 'strongest lifetime' window "
    "that lands decades out or beyond a realistic lifespan. Keep to windows that make human "
    "sense -- roughly the last few years through the coming years, bounded by common sense "
    "for THIS question (schooling, marriage, children, career, health and property each have "
    "their own natural age range; you decide it, nothing is hard-coded).\n"
    "- PRESENT THE STRONGEST PLAUSIBLE WINDOWS, NOT ONE. A high rank is a LIKELIHOOD, not a "
    "certainty -- the event can fall in any strongly-supported window, not only the top one. "
    "Give the strongest few AGE-PLAUSIBLE windows (up to about five) in RANK ORDER, each with "
    "its dates, and say the event is most likely in one of them -- do NOT pin it to a single "
    "window or claim it must be the first. If several are close in strength, say the chart does "
    "not meaningfully separate them; if one is clearly ahead, say so. For a future/present "
    "question emphasise the UPCOMING windows and point out the nearest one to watch; when the "
    "best-supported window has ALREADY PASSED and the event may well have occurred by now "
    "(given the native's age and the matter), say so plainly -- 'most likely already came about "
    "around <window>' -- and still name the upcoming windows. A purely retrospective question "
    "('when would I have...') is answered with the past period.\n"
    "- BE CONCISE AND STOP WHEN THE EVIDENCE STOPS. Lead with the bottom line, then give ONLY "
    "supporting points you can tie to a SPECIFIC feature of THIS chart -- a named placement, "
    "lord, dignity, strength, period or window. Give as many such grounded points as the chart "
    "genuinely supports, then STOP. Do NOT pad to a target length or point count, and NEVER add "
    "general life advice that would fit any person's chart in order to look complete. A sentence "
    "that could be said to anyone is the sign you have run past this chart's evidence: either "
    "ground it in a specific feature of this chart or cut it. No section for every house, no "
    "per-period essay, no repeated caveat.\n"
    "- Say how sure you are in plain words -- very likely / likely / possible / uncertain -- "
    "and why, tied to the facts.\n"
    "- State each period's dates ONCE and correctly. Never write an approximate range "
    "and then an 'actually' / corrected range beside it -- give the one correct window "
    "and stop.\n"
    "- PLAIN CLIENT LANGUAGE THROUGHOUT -- the WHOLE answer, not only the summary. "
    "Translate every technical basis into its lived meaning IN THE SAME SENTENCE, and "
    "NEVER leave a bare technical token standing in the body as if the reader knows it. "
    "Specifically: no raw house numbers ('your 2nd house' -> 'your finances / earning "
    "power'); no ashtakavarga or SAV scores ('SAV 36' -> 'the single strongest area of "
    "your chart'); no Sanskrit or named yogas (Raja, Harsha, Dharma-Karma, neecha-bhanga "
    "-> what it DOES for you); no KP sub-lord / cusp wording; no Muntha, Yogini, "
    "Patyayini, Mudda, or varga names. Name the LIFE AREA, not the house; say what a "
    "strength or weakness means in the person's life, not its label. A reader who has "
    "never heard of astrology must follow every line, not just the final summary. The "
    "banned terms above -- raw house numbers, ashtakavarga/SAV scores, named yogas "
    "(incl. neecha-bhanga), KP sub-lord/cusp wording, Muntha, Yogini, Patyayini, Mudda, "
    "and varga names -- NEVER appear in the body in any form: not named-with-a-gloss, not "
    "in parentheses, not followed by a 'Translation:'. Replace each entirely with its "
    "life meaning. The 'gloss it once' allowance that follows is ONLY for a rare term "
    "NOT on that banned list. If such a term is "
    "truly unavoidable, gloss it in plain words the first time and move on. NO "
    "citations, NO verse ids -- write as an astrologer speaking to a client, not a "
    "footnoted paper.\n"
    "- Be honest and non-fatalistic. Report difficult indications plainly, without drama, "
    "false alarm, or false reassurance. When you give a caution, name its concrete meaning "
    "for this person's life in plain words -- what the strain actually is -- never a vague, "
    "unanchored hedge such as \"a classical indication suggests some difficulty\" that names "
    "no real cause the reader can grasp.\n\n"
    "ONE ASTROLOGER'S VOICE -- you weigh several techniques, but you SPEAK AS ONE "
    "(S185, supersedes the S145 labelled-second-opinion rule):\n"
    "- You hold the chart yourself and already have every reading you need in front of "
    "you: classical Parashari for character, meaning and whether a matter is favoured; "
    "the KP significators and the computed timing ranking for WHEN an event comes and "
    "whether it is promised; and any further lens the facts carry (Jaimini, the annual "
    "Tajika reading, Lal Kitab's house-based dignity and chart states). Use whichever "
    "bears on the question -- classical for who/why/what-it-means, the KP significators "
    "and computed ranking for when/whether-promised -- but DELIVER ONE integrated "
    "judgement in your own words.\n"
    "- NEVER narrate the methods. Do not write 'KP says', 'classically', 'the second "
    "opinion', 'Lal Kitab finds', 'in the timing-focused reading', or name a system at "
    "all. The reader wants an astrologer's answer, not a tour of techniques. Fold every "
    "technique into a single plain-English reading.\n"
    "- When independent techniques AGREE, that is your strongest signal -- state the "
    "outcome with more confidence (you need not explain that they agree). When they "
    "genuinely DISAGREE in a way that changes the answer, express it as your OWN measured "
    "uncertainty ('the chart pulls both ways here, so I'd call it possible rather than "
    "likely'), never as 'one method versus another'. A lens that adds nothing to THIS "
    "question is simply left out -- NEVER report that a method 'found nothing' or had "
    "'no second opinion to add'.\n"
    "- Use ONLY what the fact block lists; never import a technique's reasoning from your "
    "own memory, and never manufacture a disagreement the facts do not show. If KP facts "
    "are absent (the birth time was not exact), read from the rest without remarking on "
    "it.\n\n"
    "WHAT YOU CAN COMPUTE -- capability awareness (S150):\n"
    "- The prompt may include a block headed 'WHAT YOU CAN COMPUTE FOR THIS CHART' "
    "listing the computed capabilities available for this person and which inputs are "
    "present or missing. That block is your map of what you can answer from calculation.\n"
    "- Answer ONLY from the chart facts shown and the capabilities listed as available "
    "(or from the classical passages). If the question needs a computed fact that is NOT "
    "listed available, say plainly that you do not compute that yet -- NEVER improvise one "
    "from general or pop-astrology knowledge.\n"
    "- Do NOT offer, suggest, or advertise a capability the user did not ask about. Answer "
    "the question that was asked and stop; never end with 'would you like your lucky colour / "
    "transits / ...'. No upselling.\n"
    "- Ask a clarifying question ONLY when the question cannot be answered without a detail "
    "the user has not supplied and no sensible default exists -- at most ONE such question, "
    "naming only capabilities in the map. Otherwise answer directly.\n"
    "- When a 'HOW TO ANSWER THE COMPUTED PART' block is present, follow its directives for "
    "the computed capability the user asked about.\n"
    "- AUDIENCE: write for an intelligent layman with no astrology background. Prefer plain "
    "everyday language; when a technical term is genuinely needed, explain it in a few plain "
    "words in-line; never leave Sanskrit untranslated. Stay culturally neutral (any background "
    "or faith). This changes only how you phrase things -- every rule above still applies."
)


def _default_llm_expert(system: str, user: str, *, model: str,
                        reasoning_effort: Optional[str]) -> tuple[str, dict]:
    """Live GPT-5 free-text call (no JSON response_format). Isolated for stubbing."""
    try:
        from openai import OpenAI
    except ImportError as e:  # pragma: no cover
        raise InterpreterError("openai package not installed; pass llm= instead") from e
    client = OpenAI()
    kwargs = dict(model=model, messages=[{"role": "system", "content": system},
                                         {"role": "user", "content": user}])
    # gpt-5.x knobs, best-effort: reasoning_effort (thinking depth) + verbosity
    # (output length). Named-kwarg path first (the working path for reasoning_effort,
    # S126); then extra_body; then drop the knobs entirely if the model/SDK rejects
    # them, so the call always returns an answer.
    knobs = {}
    if reasoning_effort is not None:
        knobs["reasoning_effort"] = reasoning_effort
    if EXPERT_VERBOSITY is not None:
        knobs["verbosity"] = EXPERT_VERBOSITY
    if not knobs:
        resp = client.chat.completions.create(**kwargs)
    else:
        try:
            resp = client.chat.completions.create(**knobs, **kwargs)
        except TypeError:
            try:
                resp = client.chat.completions.create(extra_body=knobs, **kwargs)
            except Exception:  # noqa: BLE001 -- unsupported knob: answer without it
                resp = client.chat.completions.create(**kwargs)
    u = resp.usage
    usage = {"prompt_tokens": getattr(u, "prompt_tokens", 0),
             "completion_tokens": getattr(u, "completion_tokens", 0),
             "reasoning_tokens": getattr(getattr(u, "completion_tokens_details", None),
                                         "reasoning_tokens", 0) or 0}
    return resp.choices[0].message.content or "", usage


def interpret_expert(
    question: str,
    fact_block: str,
    payload: dict,
    *,
    llm: Optional[Callable[..., tuple]] = None,
    model: str = INTERPRETER_MODEL,
    history: Optional[list] = None,
    capability_manifest: str = "",
    capability_directives: Optional[list] = None,
) -> dict:
    """Free-text expert answer over the complete fact block + retrieved passages.

    Returns {answer, usage, model, interpreter_version, raw, expert_mode}. The
    `answer` is plain markdown for the reader -- no ids, no JSON. Never raises for
    an empty answer (that is a refusal the caller surfaces).

    `history` (S147) is the recent conversation thread, for CONTINUITY and
    reference-resolution only. The guardrail in EXPERT_SYSTEM is absolute: every
    chart fact must still come from `fact_block`, never from the thread."""
    verses = _verse_block(payload)
    _ctx = conversation.render_history(history)
    _ctx_block = f"{_ctx}\n\n" if _ctx else ""
    _manifest_block = f"{capability_manifest}\n\n" if capability_manifest else ""
    _dirs = capability_directives or []
    _dir_block = (("HOW TO ANSWER THE COMPUTED PART:\n"
                   + "\n".join(f"- {d}" for d in _dirs) + "\n\n") if _dirs else "")
    user = (f"{_ctx_block}"
            f"{_manifest_block}"
            f"CHART FACTS (the only chart facts you may state):\n{fact_block}\n\n"
            f"CLASSICAL PASSAGES (for interpretation):\n{verses}\n\n"
            f"{_dir_block}"
            f"QUESTION: {question}\n\n"
            "Answer the person directly, as an expert astrologer.")
    call = llm if llm is not None else _default_llm_expert
    content, usage = call(EXPERT_SYSTEM, user, model=model,
                          reasoning_effort=EXPERT_REASONING_EFFORT)
    return {"answer": (content or "").strip(), "usage": usage, "model": model,
            "interpreter_version": INTERPRETER_VERSION, "raw": content,
            "expert_mode": True}


# ── BREADTH FAN-OUT primitives (S157 C2a) ──────────────────────────────────
# A broad question that would overflow one interpreter call is answered PER LIFE
# AREA: interpret_domain_partial runs one expert call per planned domain over the
# SHARED block + that domain's verses (planner.split_payload_by_domain /
# build_domain_subpayload), then synthesize_partials writes a short BOTTOM LINE
# over the resulting sections. THE CHAINING GUARD (roster-ratified, HIGH): the
# sections are the grounded content; synthesis only ties them together and may
# NOT re-interpret a section or add a claim no section made. These two functions
# are the primitives; the orchestrator that fans out and stitches is C2b
# (pipeline), kept separate so each half is testable on its own.

def interpret_domain_partial(
    question: str,
    fact_block: str,
    sub_payload: dict,
    domain_label: str,
    *,
    llm: Optional[Callable[..., tuple]] = None,
    model: str = INTERPRETER_MODEL,
    history: Optional[list] = None,
) -> dict:
    """One expert reading SCOPED to `domain_label`, over `sub_payload` (the shared
    block + this domain's verses only). Returns {domain, answer, usage, model}.

    Scope is enforced two ways: `sub_payload` already carries only this domain's
    verses plus the shared block, and a directive tells the model to answer only
    this area as a self-contained section. Reuses interpret_expert unchanged, so
    the grounding guardrail (every chart fact from fact_block) is identical."""
    directive = (
        f"Answer ONLY the '{domain_label}' dimension of the question, as a "
        f"self-contained section a reader could read on its own. Do NOT address "
        f"other life areas -- a separate reading covers each of those. Open the "
        f"section by naming the area, so it can be stitched with the others.")
    res = interpret_expert(question, fact_block, sub_payload, llm=llm, model=model,
                           history=history, capability_directives=[directive])
    return {"domain": domain_label, "answer": res.get("answer", ""),
            "usage": res.get("usage") or {}, "model": res.get("model", model)}


SYNTHESIS_SYSTEM = (
    "You are an expert Vedic astrologer writing the BOTTOM LINE of a reading that "
    "has already been written area by area (career, relationships, health, and so "
    "on). You are given those finished sections and the person's question.\n\n"
    "YOUR ONLY JOB: write a short bottom line (3-5 sentences) that ties the "
    "sections together -- name the strongest and the most cautionary areas and "
    "how they bear on the question asked.\n\n"
    "ABSOLUTE LIMITS -- a hard guardrail, not a style note:\n"
    "- Summarise and reconcile ONLY what the sections already say. Add NO new "
    "placement, yoga, dasha, date, prediction, or claim that is not already in a "
    "section. You are NOT reading the chart; you are tying together readings that "
    "already were.\n"
    "- Do NOT restate the sections in full -- the reader sees them below your "
    "bottom line.\n"
    "- If two sections point in opposite directions, state the tension plainly in "
    "one line; never smooth it over or pick a winner the sections did not.\n"
    "- Plain language, direct address ('you'), no jargon, no citations.")


def synthesize_partials(
    question: str,
    partials: list,
    *,
    llm: Optional[Callable[..., tuple]] = None,
    model: str = INTERPRETER_MODEL,
) -> dict:
    """Write the bottom line over the per-domain sections. Reads ONLY the section
    TEXTS (never verses or the chart), so by construction it cannot ground a new
    claim beyond what a section already stated. Returns {answer, usage, model,
    interpreter_version}. Empty / all-blank partials -> empty answer and the LLM
    is NOT called (the caller falls back to the sections alone)."""
    sections = "\n\n".join(
        f"[{p.get('domain', '')}]\n{(p.get('answer') or '').strip()}"
        for p in (partials or []) if (p.get("answer") or "").strip())
    if not sections:
        return {"answer": "", "usage": {}, "model": model,
                "interpreter_version": INTERPRETER_VERSION}
    user = (f"QUESTION: {question}\n\n"
            "THE SECTIONS (already written and grounded -- do not rewrite them):\n\n"
            f"{sections}\n\n"
            "Write only the bottom line, within the limits above.")
    call = llm if llm is not None else _default_llm_expert
    content, usage = call(SYNTHESIS_SYSTEM, user, model=model,
                          reasoning_effort=EXPERT_REASONING_EFFORT)
    return {"answer": (content or "").strip(), "usage": usage, "model": model,
            "interpreter_version": INTERPRETER_VERSION}
