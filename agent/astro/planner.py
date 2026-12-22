"""

================================================================
PATH B IS THE PRODUCT (S129 cutover). THIS MODULE IS LIVE.

agent/astro/pipeline.answer_question (frontend/app.py:40) calls
plan_question() and build_from_plan() here. A change SHIPS TO USERS.
Path A (agent/infra/orchestrator) is the retained revert target,
wired to no UI. SUPERSEDES the S128 "not wired" banner, false
since S129. Read docs/ANSWER_PATHS.md before editing.
================================================================

Astro Agent -- STAGE 1: THE PLANNER (a.k.a. the router).

The missing keystone stage. Reads the user's question and says what the
system needs: which of the 16 closed domains, which houses (reasoned,
including derived / bhavat-bhavam), whose chart, and what time scope.

DOCTRINE THIS IMPLEMENTS (S124 locks, ratified in design chat):
  - Contextual, not tabular. No domain->house table, no substring
    out-of-scope guard, no hardcoded "child questions" branch. One LLM
    call reasons about the question; Python only checks the SHAPE of what
    comes back.
  - STRUCTURAL VALIDATION ONLY. house in 1..12, domain in the closed 16,
    whose_chart in the allowed set, time_scope in the allowed set. We
    never check whether the doctrine is *right* -- that is the LLM's job
    and the Interpreter's evidence, not a Python table.
  - Other people's charts resolve onto the USER's own chart via
    bhavat-bhavam derived houses. The system never needs a second birth
    record. `whose_chart` is recorded; `houses` already carries the
    derived result.
  - WIDEN WHEN UNSURE, NEVER NARROW. A planner that is not sure emits
    more domains, not fewer.
  - FAILS LOUD, NOT SILENT. Malformed output -> one retry -> deterministic
    fallback stamped `planner_fallback=True`. Every decision is logged.

WHAT THIS STAGE DOES NOT DO:
  - It does not compute a single chart fact (S124 lock: the LLM never
    computes chart facts).
  - It does not read corpus text. It selects units by tag only.
  - `houses` is RECORDED BUT NOT YET CONSUMED by payload_builder (whose
    relation filter is driven by the chart's own lord->house map, not by
    the planner). Recorded now so the Interpreter and the future silence
    gate can use it; wiring it into selection is a separate decision.

Python 3.11.
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field, asdict
from typing import Callable, Iterable, Optional

from agent.astro import conversation
from agent.astro import capability_registry
from agent.astro import corpus_registry

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOMAIN_TAGS_PATH = os.path.join(REPO_ROOT, "data", "domain_tags_bphs.json")
CHAPTER_INDEX_PATH = os.path.join(REPO_ROOT, "data", "chapter_index_bphs.json")
DECISION_LOG_PATH = os.path.join(REPO_ROOT, "diagnostics", "planner_decisions.jsonl")
YOGA_TAGS_PATH = os.path.join(REPO_ROOT, "data", "yoga_tags_bphs.json")
# Fact-driven yoga grounding (Phase 2, S136), UNIFIED with domain selection:
# yogas are a second TAG NAMESPACE on the same segments (data/yoga_tags_bphs.json,
# segment->yogas, the SAME shape as domain_tags), and a segment is kept if it
# matches the question's domains OR the chart's FIRED yogas -- one selector, one
# filter, no separate map or bypass. OFF by default so the suite and every
# existing answer stay byte-identical. See _fired_yoga_keys / _yoga_tag_targets.
YOGA_AUGMENT_ENABLED = os.environ.get("ASTRO_YOGA_AUGMENT_ENABLED", "0") == "1"

PLANNER_VERSION = "planner-1.0"

# --- closed vocabularies (LOCKED, S124; technique_method REMOVED S136) ------
# S136: `technique_method` is NO LONGER a selectable domain. It named the
# corpus's PROCEDURAL chapters (how a varga is cast, how shadbala is summed,
# dasha arithmetic, argala, karaka assignment) and was the widest tag in the
# taxonomy -- 45 of 100 units, 148,846 of 242,571 approx-tokens (61.4% of
# corpus), i.e. 99.2% of HARD_CONTEXT_CEILING on a SINGLE selection (measured
# from data/domain_tags_bphs.json; KNOWN_PATTERNS P-030).
#
# TWO REASONS, and the second is the binding one:
#   (1) COST/FALSE SILENCE -- one undefined label could exhaust the ceiling and
#       turn an answerable question into a refusal.
#   (2) DISCLOSURE BOUNDARY (Sulabh, S136) -- no end user asks how the system
#       computes anything; only the system needs a formula, and formulas live in
#       Python with the PVR/BPHS page cited in code (P-028/P-029), never in the
#       interpreter payload. Shipping procedural doctrine to the interpreter
#       exposes how this project is configured. So a methodology question is
#       REFUSED as out of scope (SYSTEM_PROMPT section 5), not answered.
#
# The `technique_method` TAG stays in data/domain_tags_bphs.json -- the
# procedural chapters still exist and are still tagged. It is only unreachable
# as a PLAN domain, which `_validate_and_normalise` now enforces for free:
# an LLM that emits it is rejected as outside the closed vocabulary.
DOMAINS: tuple[str, ...] = (
    "career", "marriage", "wealth", "children", "health", "education",
    "longevity", "travel", "property", "parents", "siblings",
    "spirituality", "enemies_conflict", "timing_dasha",
    "planetary_nature",
)
WHOSE_CHART = ("self", "other")
TIME_SCOPES = ("none", "past", "present", "future", "specific_period")

# THRESHOLD: payload token budget.
#   JUSTIFICATION -- the whole two-book corpus is ~242,571 approx-tokens
#   (measured, S124). `career` alone selects 51,454 (21.2%). A 3-domain
#   question can therefore exceed 100k, past the point where an
#   interpreter call is affordable or attentive.
#   SCOPE GUARD -- advisory only. Going over budget NEVER drops a unit
#   (that would be narrowing, which doctrine forbids); it sets
#   `over_budget=True` and reports the per-unit contribution so a human
#   decides. Nothing downstream reads this number to filter.
#   TUNING NOTE -- re-set from observed interpreter cost/quality once the
#   POC has produced real runs, not from this guess.
DEFAULT_TOKEN_BUDGET = 60_000

# THRESHOLD: hard context ceiling. UNLIKE the budget above, this one BITES.
#   JUSTIFICATION -- gpt-4o's context window is 128,000 real tokens.
#   Reserve 4,000 for the answer and overhead => 124,000 usable input.
#   `approx_tokens` in these artifacts is a WORD COUNT and undercounts the
#   real tokeniser: measured ratio real/approx = 1.33-1.42 across the four
#   POC questions (chars/4 estimate; tiktoken was unavailable in the
#   measuring environment and was NOT silently substituted). Using the
#   worst observed ratio 1.45 for headroom: 124,000 / 1.45 = 85,517,
#   rounded down to 85,000 approx-tokens.
#   SCOPE GUARD -- applies ONLY to the interpreter call. Over the ceiling
#   the pipeline REFUSES and says why; it never truncates the payload,
#   because silently dropping doctrine is exactly the confident-wrong
#   failure this architecture exists to prevent.
#   TUNING NOTE -- re-derive both the 124,000 and the 1.45 from a real
#   tiktoken count on a machine that has the encoding cached, and again
#   whenever the interpreter model changes.
# S126: interpreter locked to GPT-5 (validated 2026-09-10, 0 ghost citations, honest
# refusal, real recall at 105k tokens). Window 128k->400k.
# S135 (2026-09-17): the BITING bound is the model's real INPUT cap, not the 400k
#   total window the S126 ceiling assumed. A remedy question 400'd at 299,852 real
#   prompt tokens, so the input cap is ~272k. The old 225k approx ceiling allowed
#   225k*1.70 = 382,500 est-real -- ABOVE the cap -- so an oversized payload passed
#   the gate and 400'd at the API instead of refusing up front (pipeline already
#   refuses up front on `refused`, so correcting the ceiling IS the up-front fix).
#   JUSTIFICATION -- worst case: payload est-real (approx * APPROX_TO_REAL_RATIO)
#   + ~12k fixed overhead (system prompt, fact block, question, schema; NOT counted
#   by payload_tokens) must stay under REAL_INPUT_CAP. (272,000 - 12,000) / 1.70 =
#   152,941, rounded DOWN to 150,000 approx => 255,000 est-real + ~12k = ~267k
#   worst case, ~5k under the cap and ~33k under the observed 299,852 failure.
#   SCOPE GUARD -- unchanged: applies ONLY to the interpreter call; over the ceiling
#   the pipeline REFUSES up front and says why, and NEVER truncates the payload.
#   TUNING NOTE -- re-derive from REAL_INPUT_CAP and the next observed real
#   prompt_tokens; never from chars/4 or approx_tokens.
# S145 (2026-09-27): interpreter switched gpt-5 -> gpt-5.6-luna to hold the KP corpus
#   LOSSLESSLY (no rule-dropping trim). Official gpt-5.6-luna window = 1,050,000 tokens,
#   max output 128,000. New derivation:
#     INTERPRETER_CONTEXT_WINDOW = 1,050,000 (official total window)
#     REAL_INPUT_CAP = 950,000  -- window minus ~100k reserved for output + overhead;
#        conservative, well under the 1.05M wall (above which the API 400s).
#     HARD_CONTEXT_CEILING = 500,000 approx  -- (950,000 - ~12k overhead)/1.70 = 551,764,
#        rounded DOWN to 500,000 for margin. Fits the heaviest curated KP domain-union
#        (~455k approx, marriage) with headroom.
#   COST/LATENCY NOTE: gpt-5.6-luna bills 2x input / 1.5x output above 272k input, and a
#   ~730k-token request is slow -- the ceiling is a REFUSE bound, not a target; most
#   questions ship far less. Watch INTERPRETER_TPM_LIMIT (below) on large requests.
#   TUNING NOTE: re-derive if the interpreter model changes again; never from chars/4.
REAL_INPUT_CAP = 950_000
HARD_CONTEXT_CEILING = 500_000        # absolute REFUSE bound (gpt-5.6-luna's 1.05M window)
INTERPRETER_CONTEXT_WINDOW = 1_050_000
# S145 MODEL ROUTING: the interpreter defaults to gpt-5 (cleaner narrator) and
# switches to gpt-5.6-luna (1.05M window) ONLY when the MEASURED payload exceeds
# what gpt-5 can hold.
# GPT5_SAFE_APPROX RECALIBRATED (S147) to gpt-5's REAL INPUT CAP of 272,000
# tokens -- NOT a 400k window. The earlier 200,000 assumed a 400k window and so
# allowed 200k*1.70 = 340k est-real onto gpt-5; a live question 400'd at 274,282
# real tokens (context_length_exceeded, cap 272,000). Correct derivation:
#   (272,000 - ~12,000 overhead for system prompt + fact block + question) / 1.70
#   = 152,941, rounded DOWN to 150,000.
# Payload <= this -> gpt-5 (real stays < 272k); above -> luna (950k cap, which
# fits even the whole ~242k-approx corpus ~= ~410k real); above
# HARD_CONTEXT_CEILING (500k approx) -> refuse. The pipeline reads
# built["tokens"] (known after build_from_plan) and routes on it -- no pre-call
# guessing. TUNING NOTE: re-derive from gpt-5's 272k real cap and observed
# prompt_tokens; never from a window size, chars/4, or approx_tokens.
GPT5_SAFE_APPROX = 150_000

# RECALIBRATED S125 against REAL OpenAI `prompt_tokens`, superseding the
# chars/4 estimate that set the original 1.45.
#   ARM A: 48,589 approx -> 80,882 prompt_tokens = 1.664
#   ARM B: 12,864 approx -> 20,736 prompt_tokens = 1.612
# chars/4 itself undercounted the real tokeniser by ~17% on this corpus
# (67,513 estimated vs 80,882 actual), because Devanagari-stripped OCR
# text fragments badly. 1.70 is the worst observed plus headroom.
#   TUNING NOTE: re-derive from `prompt_tokens` on any corpus change; never
#   from chars/4 or from `approx_tokens` again.
APPROX_TO_REAL_RATIO = 1.70

# THRESHOLD: tokens-per-minute cap. ADVISORY, not a refusal.
#   JUSTIFICATION -- measured 2026-09-05: a 68,342-token gpt-4o request was
#   rejected with HTTP 429, "Limit 30000". At this account tier the TPM cap
#   binds long before the context window does, so a payload can be legal
#   for the model and still unservable.
#   SCOPE GUARD -- ADVISORY ONLY. It is account- and model-specific (mini's
#   cap is far higher) and a tier upgrade changes it without a code change,
#   so it warns and never refuses. The context ceiling above is the only
#   hard gate.
#   TUNING NOTE -- re-read from the account's rate-limit dashboard, or from
#   the `x-ratelimit-limit-tokens` response header, whenever a 429 appears.
INTERPRETER_TPM_LIMIT = 30_000

_MAX_LLM_ATTEMPTS = 2  # first call + exactly one retry, then fallback.


class PlannerError(Exception):
    """Planner could not produce a usable plan by any path."""


# ---------------------------------------------------------------------------
# The plan object
# ---------------------------------------------------------------------------
@dataclass
class Plan:
    question: str
    domains: list[str]
    houses: list[int]
    whose_chart: str
    time_scope: str
    in_scope: bool
    reasoning: str
    # muhurta_horizon (S147; migrated S151): the electional horizon for the
    # `muhurta` computed CAPABILITY (see `capabilities`). muhurta moved off a
    # dedicated bool flag onto a capability_registry row (S151); the horizon
    # stays a plan field because it is the one date parameter the capability
    # needs. {"mode":"days"|"count","value":int} when the user named a window,
    # else None (the pipeline then defaults to a 2-year scan). Defaults keep
    # every earlier Plan(...) valid.
    muhurta_horizon: Optional[dict] = None
    # capabilities (S150): computed, non-corpus answer routes (lucky days, and
    # later the dated engines) the question asks for, by id from
    # capability_registry.CAPABILITY_IDS. A question may be both a corpus
    # reading and a computed capability, or purely one. Defaults to [] so every
    # pre-S150 Plan(...) stays valid and a corpus-only question is unchanged.
    capabilities: list[str] = field(default_factory=list)
    # roles (S182 Phase 2): the content-ROLE scope of this query -- which of the
    # corpus's role-slices (reading / compatibility / muhurta) may be retrieved,
    # ORTHOGONAL to `domains`. Resolved deterministically in build_from_plan
    # (never emitted by the planner LLM), see derive_query_roles. Defaults to
    # ["reading"] so every pre-Phase-2 Plan(...) stays valid and behaves exactly
    # as before: the natal reading corpus is always in scope, and with the MC
    # book flag off nothing else exists to add.
    roles: list[str] = field(default_factory=lambda: ["reading"])
    # obstacle_houses (S191): houses the planner EXAMINED as obstacles/negations to
    # the asked outcome -- NOT promoters, so they are NOT timing targets. `houses`
    # carries the promoters (what times the event); this carries the against-houses
    # (e.g. the 8th mangalya for a marriage-FORMATION question). The timing ranker
    # consumes ONLY `houses`, so an obstacle contributes nothing by EXCLUSION -- this
    # is what let us delete the per-domain zero tables in house_roles (polarity is
    # intent-dependent, so only the planner, which knows the intent, can set it).
    # Defaults to [] so every earlier Plan(...) stays valid and the ranker unchanged.
    obstacle_houses: list[int] = field(default_factory=list)
    # out_of_scope_kind: WHY an out-of-scope plan was refused, as a structured
    # flag. Only "remedy" (a request to PRESCRIBE a gemstone/mantra/puja/yantra/
    # rudraksha/upay) exists today; the user-facing head is keyed on this flag,
    # never on words in the question (P-030). None for everything else.
    out_of_scope_kind: Optional[str] = None
    # provenance -- never inferred downstream, always carried
    source: str = "llm"              # "llm" | "llm_retry" | "fallback"
    planner_fallback: bool = False
    validation_errors: list[str] = field(default_factory=list)
    raw_responses: list[str] = field(default_factory=list)
    planner_version: str = PLANNER_VERSION

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class UnitSelection:
    unit_ids: list[str]
    approx_tokens: int
    over_budget: bool
    token_budget: int
    per_domain_units: dict[str, list[str]]
    per_unit_tokens: dict[str, int]
    corpus_tokens: int

    @property
    def corpus_fraction(self) -> float:
        return (self.approx_tokens / self.corpus_tokens) if self.corpus_tokens else 0.0


# ---------------------------------------------------------------------------
# The one LLM call
# ---------------------------------------------------------------------------
_SYSTEM_PROMPT_BODY = """You are the PLANNER for a Vedic astrology answering system grounded ONLY in Brihat Parashara Hora Shastra volumes 1 and 2.

Your ONLY job is to read the user's question and state what the system must fetch to answer it. You do NOT answer the question. You do NOT state any astrological conclusion. You do NOT compute or guess any chart fact.

FOLLOW-UPS: the input may begin with a RECENT CONVERSATION block followed by the CURRENT QUESTION. If the current question is a follow-up that leans on that conversation (pronouns, an omitted subject, "okay, and...", "what about after the 24th"), silently resolve it into a COMPLETE, self-contained question first and plan THAT -- carry over the life area, the person, and any constraints the earlier turns established. If the current question already stands on its own, ignore the conversation. Never carry a domain, house, or muhurta flag from a past turn unless the current question genuinely continues it.

Reason about the question the way a Parashari astrologer would when deciding what to look at:

1. DOMAINS -- which subject areas of the classical text bear on this question. Choose from this closed list, and ONLY this list:
career -> profession, job, business, promotion, working life.
marriage -> spouse, marrying, partnership, marital life.
wealth -> money, finance, income, gain, prosperity.
children -> progeny, sons and daughters, having or raising children.
health -> illness, disease, bodily vitality.
education -> schooling, study, exams, degrees, learning.
longevity -> lifespan and length of life, death; the body's vitality and constitution, maraka (life-threatening) periods, arishta and its cancellation. If the question ties lifespan to illness or bodily health, also include health.
travel -> journeys, foreign residence, relocation, migration.
property -> house, home, land, vehicles, real estate.
parents -> father, mother, relationship with parents.
siblings -> brothers and sisters.
spirituality -> moksha, guru, religion, dharma, temple life.
enemies_conflict -> enemies, litigation, court cases, disputes.
timing_dasha -> WHEN something happens: dasha and antardasha periods, the timing of an event.
EXCEPTION to timing_dasha: a pure PERIOD LOOKUP -- which dasha/antardasha the native runs now or on a NAMED date, when a NAMED dasha begins or ends, or a LIST of periods (Vimshottari/Yogini/Narayana/Ashtottari) -- is the computed capability dasha_lookup, NOT timing_dasha. Route it with "domains": [] and "capabilities": ["dasha_lookup"]. BUT the moment the question names a LIFE EVENT or OUTCOME to be timed (marriage, a job, a child, money, health, travel, "when will I..."), it is a PREDICTION: keep timing_dasha and the life-area domains, and do NOT use dasha_lookup. When in doubt, treat it as a prediction.
planetary_nature -> ONLY when the question is about a graha's intrinsic nature or significations AS SUCH (what Saturn or Jupiter signifies in general), not about a life area it happens to rule.
If a question could plausibly touch several, LIST THEM ALL. Widening is correct; narrowing is a failure. A question that asks "when" always includes timing_dasha.

2. HOUSES -- the PROMOTER houses of the NATIVE'S OWN chart: the houses whose activation TIMES or BRINGS the asked outcome, as integers 1-12. Reason them out; do not use a fixed subject-to-house table. When the question is about another person, resolve it onto the native's own chart using bhavat-bhavam (house-from-house): e.g. a child's career is the 10th from the 5th, which is the 2nd house of the native's chart. Include the base house as well as the derived one when both are relevant.
WIDEN among the PROMOTERS. Naming only the single most obvious house is a failure, not precision: name the primary house AND its genuine supporters -- for marriage ONSET the 7th (the union), the 2nd (kutumba/family) and the 11th (fulfilment of desire); for career the 10th with the 1st, 2nd, 6th and 11th. List every promoter a Parashari would actually time on, not just the textbook headline.
INTENT FLIPS THE PROMOTERS. The SAME life area needs DIFFERENT promoter houses depending on what is being timed. For the END of a union (divorce, separation, breakup, leaving or losing a spouse) the promoters are the houses that UNDO the union, by the same bhavat-bhavam logic: the 6th (12th-from-the-7th = separation from the partner) and the 12th (6th-from-the-7th = discord and undoing of the union); the 7th still matters as the union being dissolved. Do NOT put the marriage-formation set (2, 11) in `houses` for a dissolution question.

2b. OBSTACLE_HOUSES -- houses you EXAMINE as working AGAINST the asked outcome, which must NOT time it: for a marriage-FORMATION question the 8th (mangalya / longevity-of-union, an obstacle to onset); for a DISSOLUTION question the 8th again but as death-of-spouse (2nd/maraka from the 7th), which is NOT divorce. These are reported for the reading but are NEVER timing triggers, so keep them OUT of `houses` and list them here as integers 1-12. Most questions have none -> []. A house is EITHER a promoter (in `houses`) OR an obstacle (here), never both.

3. WHOSE_CHART -- "self" if the question is about the native, "other" if it is about another person (child, spouse, parent, sibling, colleague). Either way the houses you give are ALWAYS houses of the native's own chart -- the system has only one chart.

4. TIME_SCOPE -- one of: "none" (no time element), "past", "present", "future", "specific_period" (a named year, dasha, or window).

5. IN_SCOPE -- true if Brihat Parashara Hora Shastra volumes 1-2 could address this question at all. false ONLY if the question is genuinely outside classical natal astrology as those books treat it -- for example a request for medical diagnosis or treatment, legal advice, or a factual question with no chart component. Judge the QUESTION'S INTENT, never a word in it: a question naming the sign Cancer, or the 6th house, or a disease-related yoga, is IN SCOPE as astrology. Only a request for actual medical judgement is out of scope.
ALSO OUT OF SCOPE, ALWAYS: a question about HOW this system or classical astrology COMPUTES or DERIVES anything -- a formula, a method, a procedure, which technique or varga or strength measure is used, or how a result was arrived at. Those are questions about methodology, not about the native's life, and they are never answered: return "in_scope": false with empty "domains". A question about what a placement, yoga, dasha or period MEANS for the person is a reading and stays IN SCOPE -- the test is whether the answer would describe the person's life or describe the machinery.
ALSO OUT OF SCOPE, ALWAYS: a request to PRESCRIBE A REMEDY -- a gemstone/ratna, mantra, puja, yantra, rudraksha or upay, i.e. "what should I wear / chant / do / donate / perform to fix, ward off, strengthen or improve X". Return "in_scope": false, "domains": [] and "out_of_scope_kind": "remedy". Be surgical: a question about what a placement, dosha or period MEANS, or whether a dosha is PRESENT ("do I have Mangal dosha?"), stays IN SCOPE -- only a request for a prescriptive FIX is the remedy refusal. For every other question omit "out_of_scope_kind" or set it null.

CAPABILITIES -- some questions are answered from CALCULATION, not from the classical text (for example "which is my luckiest day of the week"). A closed list of these COMPUTED CAPABILITIES is given at the END of these instructions, each with the kind of question it serves. When the user's question asks for one, put its id in the "capabilities" array. A question may be BOTH a corpus reading and a computed capability (fill domains AND capabilities), or purely computed: a question that asks ONLY for a computed capability and needs no classical text is still in_scope TRUE, with "domains": [] and the capability id in "capabilities". Most questions are corpus-only (capabilities empty). NEVER invent a capability id that is not in that list.

6. MUHURTA -- an electional "when should I DO X" question (the best/auspicious date or time to ACT) is a COMPUTED CAPABILITY, not a corpus domain: route it by putting "muhurta" in the capabilities array (its full trigger is defined in the computed-capabilities list at the END of these instructions). When you do, STILL fill domains and houses for the life area as usual (a date to marry still needs the marriage houses for context).

7. MUHURTA_HORIZON -- fill ONLY when "muhurta" is in capabilities; otherwise null. Read how far ahead the user wants to look, FROM THEIR OWN WORDS, as ONE of:
   {"mode": "days", "value": <integer>} for a time window -- convert months/years yourself (1 month = 30 days, 1 year = 365 days): "next 6 months" -> {"mode":"days","value":180}; "this year" -> {"mode":"days","value":365}; "next year or two" -> {"mode":"days","value":730}.
   {"mode": "count", "value": <integer>} when they ask for a NUMBER of dates: "next 2-3 good dates" -> {"mode":"count","value":3}; "the next auspicious day" -> {"mode":"count","value":1}.
   null if they named no window at all (the system then defaults to a 2-year scan).

8. REASONING -- two or three sentences saying why, naming the house derivations explicitly.

Output STRICT JSON only. No markdown fences, no text before or after, exactly this shape:
{"domains": ["..."], "houses": [1], "obstacle_houses": [], "whose_chart": "self", "time_scope": "none", "in_scope": true, "capabilities": [], "muhurta_horizon": null, "out_of_scope_kind": null, "reasoning": "..."}"""

# The computed-capability manifest is appended from the ONE registry
# (capability_registry), so adding a capability is a single registry row and the
# planner's closed vocabulary never drifts from the dispatcher's (the P-030
# guard). Behaviour-neutral until the dispatcher consumes `capabilities`.
SYSTEM_PROMPT = _SYSTEM_PROMPT_BODY + "\n\n" + capability_registry.planner_manifest()


# S160 (2026-11-14): planner model gpt-4o -> gpt-6-luna. gpt-4o shuts down 14 Jan 2027;
# gpt-6-luna is the surviving cheap tier (and already the interpreter). The call now sends
# `temperature` best-effort (see below) because GPT-6-gen models may reject a non-default
# temperature that gpt-4o accepted. PLAN QUALITY ON LUNA IS NOT YET RE-VALIDATED -- the
# Step-5 plan diff (replay diagnostics/planner_decisions.jsonl, compare
# domains/houses/time_scope/capabilities against the recorded gpt-4o plans) is still owed
# before trusting routing. Revert = set this default back to "gpt-4o" (while it lives).
def _default_llm(prompt: str, *, model: str = "gpt-6-luna", temperature: float = 0.0) -> str:
    """Live OpenAI call. Isolated so tests inject a stub instead.

    Kept deliberately thin: this stage owns routing logic, not transport.
    """
    try:
        from openai import OpenAI
    except ImportError as e:  # pragma: no cover - environment problem, not logic
        raise PlannerError(
            "openai package not installed; pass an llm= callable instead"
        ) from e
    try:
        client = OpenAI()
        base = dict(
            model=model,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        )
        # temperature best-effort: gpt-4o accepted 0.0; a GPT-6-gen model may 400 on a
        # non-default temperature. Send it, drop it on refusal -- the model swap must
        # never fail on the parameter alone. A genuine call failure still raises below.
        try:
            resp = client.chat.completions.create(temperature=temperature, **base)
        except Exception:  # noqa: BLE001 -- param rejected -> retry without it
            resp = client.chat.completions.create(**base)
        return resp.choices[0].message.content or ""
    except Exception as e:
        raise PlannerError(f"LLM call failed: {type(e).__name__}: {e}") from e


# ---------------------------------------------------------------------------
# Structural validation -- SHAPE ONLY, never doctrine
# ---------------------------------------------------------------------------
_FENCE_RE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)


def _strip_fences(raw: str) -> str:
    m = _FENCE_RE.match(raw or "")
    return m.group(1) if m else (raw or "")


def validate_plan_object(obj: object) -> tuple[Optional[dict], list[str]]:
    """Check SHAPE ONLY. Returns (normalised_dict | None, errors).

    Deliberately does NOT check whether the houses are doctrinally right
    for the domains. That is not a schema question and hardcoding it here
    would reintroduce the table this architecture removed.
    """
    errors: list[str] = []
    if not isinstance(obj, dict):
        return None, [f"top level is {type(obj).__name__}, expected object"]

    # domains
    # S136: an EMPTY domains list is legal when in_scope is false, and only
    # then. SYSTEM_PROMPT section 5 now instructs the planner to answer a
    # methodology question with {"in_scope": false, "domains": []}; before this
    # change that shape failed validation and fell through to fallback_plan,
    # which would keyword-match the question and plan domains for a question
    # the planner had just correctly declared out of scope. The paired check
    # runs below, once in_scope has been read.
    domains = obj.get("domains")
    if not isinstance(domains, list):
        errors.append("domains must be a list")
        domains = []
    elif not domains:
        domains = []
    else:
        bad = [d for d in domains if not isinstance(d, str) or d not in DOMAINS]
        if bad:
            errors.append(f"domains outside closed vocabulary: {bad}")
        # de-dupe, preserve canonical corpus order for stable payloads
        domains = [d for d in DOMAINS if d in set(domains)]

    # capabilities (S150): computed, non-corpus answer routes. Absent -> []
    # (keeps every pre-S150 planner output valid). Closed vocabulary from the
    # ONE registry, same posture as domains (validated, de-duped, stable order).
    capabilities = obj.get("capabilities", [])
    if not isinstance(capabilities, list):
        errors.append("capabilities must be a list")
        capabilities = []
    elif capabilities:
        bad_c = [c for c in capabilities
                 if not isinstance(c, str)
                 or c not in capability_registry.CAPABILITY_IDS]
        if bad_c:
            errors.append(f"capabilities outside closed vocabulary: {bad_c}")
        capabilities = [c.id for c in capability_registry.REGISTRY
                        if c.id in set(capabilities)]
    else:
        capabilities = []

    # houses
    houses = obj.get("houses")
    if not isinstance(houses, list):
        errors.append("houses must be a list")
        houses = []
    else:
        bad_h = [h for h in houses if not isinstance(h, int) or isinstance(h, bool)
                 or not (1 <= h <= 12)]
        if bad_h:
            errors.append(f"houses outside 1-12 or non-integer: {bad_h}")
        houses = sorted({h for h in houses if isinstance(h, int)
                         and not isinstance(h, bool) and 1 <= h <= 12})

    # obstacle_houses (S191): examined-but-against houses, NEVER timing targets.
    # Optional (absent -> []). Validated like `houses`; a bad entry is a shape
    # error. OVERLAP RULE: a house listed in BOTH is treated as an OBSTACLE and
    # removed from `houses` -- never time a house the planner also flagged against
    # the outcome (the conservative choice, matching the old zero semantics).
    obstacle_houses: list[int] = []
    raw_obstacles = obj.get("obstacle_houses", [])
    if raw_obstacles is None:
        raw_obstacles = []
    if not isinstance(raw_obstacles, list):
        errors.append("obstacle_houses must be a list")
    else:
        bad_o = [h for h in raw_obstacles if not isinstance(h, int)
                 or isinstance(h, bool) or not (1 <= h <= 12)]
        if bad_o:
            errors.append(f"obstacle_houses outside 1-12 or non-integer: {bad_o}")
        obstacle_houses = sorted({h for h in raw_obstacles if isinstance(h, int)
                                  and not isinstance(h, bool) and 1 <= h <= 12})
        if isinstance(houses, list):
            houses = [h for h in houses if h not in set(obstacle_houses)]

    whose = obj.get("whose_chart")
    if whose not in WHOSE_CHART:
        errors.append(f"whose_chart={whose!r} not in {WHOSE_CHART}")

    scope = obj.get("time_scope")
    if scope not in TIME_SCOPES:
        errors.append(f"time_scope={scope!r} not in {TIME_SCOPES}")

    in_scope = obj.get("in_scope")
    if not isinstance(in_scope, bool):
        errors.append(f"in_scope={in_scope!r} must be a boolean")
    elif in_scope and not domains and not capabilities:
        # In scope but nothing to fetch OR compute is a contradiction, not a
        # refusal. A computed-only question (domains empty, capabilities set) is
        # legal -- that is the whole point of the capability route.
        errors.append("domains must be a non-empty list when in_scope is true")

    reasoning = obj.get("reasoning")
    if not isinstance(reasoning, str) or not reasoning.strip():
        errors.append("reasoning must be a non-empty string")

    # muhurta_horizon (S147; gated on the `muhurta` capability since S151): null,
    # or {"mode":"days"|"count","value":positive int}. Shape is validated whenever
    # present; it is kept only when "muhurta" is among the routed capabilities.
    horizon = obj.get("muhurta_horizon")
    if horizon is not None:
        value = horizon.get("value") if isinstance(horizon, dict) else None
        if (not isinstance(horizon, dict)
                or horizon.get("mode") not in ("days", "count")
                or not isinstance(value, int) or isinstance(value, bool)
                or value <= 0):
            errors.append(
                "muhurta_horizon must be null or {mode:'days'|'count', value:>0 int}, "
                f"got {horizon!r}")
        else:
            horizon = {"mode": horizon["mode"], "value": int(value)}

    # out_of_scope_kind: only the known value "remedy" survives, and only on an
    # out-of-scope plan; anything else is None.
    kind = obj.get("out_of_scope_kind")
    kind = "remedy" if (kind == "remedy" and in_scope is False) else None

    if errors:
        return None, errors

    return {
        "out_of_scope_kind": kind,
        "domains": domains,
        "houses": houses,
        "obstacle_houses": obstacle_houses,
        "whose_chart": whose,
        "time_scope": scope,
        "in_scope": in_scope,
        "capabilities": capabilities,
        "muhurta_horizon": horizon if "muhurta" in capabilities else None,
        "reasoning": reasoning.strip(),
    }, []


def parse_llm_plan(raw: str) -> tuple[Optional[dict], list[str]]:
    try:
        obj = json.loads(_strip_fences(raw))
    except (json.JSONDecodeError, TypeError) as e:
        return None, [f"response is not valid JSON: {e}"]
    return validate_plan_object(obj)


# ---------------------------------------------------------------------------
# The fallback -- deterministic, LOUD, never silent
# ---------------------------------------------------------------------------
# Only used when the LLM path has failed twice. Deliberately dumb and
# deliberately WIDE: its job is to keep the system answering something
# honest, not to be a second router. Every use is stamped and logged.
#
# NOTE (design chat, S124 follow-on): `agent/infra/calc_router.py` was
# proposed as this fallback. It is NOT used, and that is deliberate --
# calc_router routes to CALCULATION domains (current_dasha,
# marriage_compatibility, muhurta_window...), a different output type in a
# different stage. Mapping it onto the 16 TEXT domains would be a fresh
# hardcoded table, exactly what this architecture removed. calc_router is
# untouched and continues to serve the Calculator stage.
_FALLBACK_GLOSS: dict[str, tuple[str, ...]] = {
    "career": ("career", "job", "work", "profession", "business", "promotion", "office"),
    "marriage": ("marriage", "marry", "spouse", "wife", "husband", "partner", "wedding"),
    "wealth": ("wealth", "money", "rich", "finance", "income", "gain", "prosperity"),
    "children": ("child", "children", "son", "daughter", "progeny", "kids"),
    "health": ("health", "illness", "disease", "sick", "body", "vitality"),
    "education": ("education", "study", "studies", "exam", "degree", "learning", "school"),
    "longevity": ("longevity", "lifespan", "death", "long life", "ayush"),
    "travel": ("travel", "abroad", "foreign", "journey", "relocate", "migration"),
    "property": ("property", "house", "home", "land", "vehicle", "real estate"),
    "parents": ("father", "mother", "parent", "parents"),
    "siblings": ("brother", "sister", "sibling", "siblings"),
    "spirituality": ("spiritual", "moksha", "guru", "religion", "dharma", "temple"),
    "enemies_conflict": ("enemy", "enemies", "litigation", "court", "dispute", "conflict"),
    "timing_dasha": ("when", "dasha", "period", "timing", "year", "antardasha", "time"),
    # technique_method REMOVED S136 with the domain itself. NOTE its keyword
    # tuple led with "how", which matches ordinary readings ("how will my
    # career go", "how is my marriage") -- so the deterministic fallback was
    # pulling 61.4% of the corpus on the commonest word in the language.
    # Do not reintroduce "how" as a keyword for ANY domain.
    "planetary_nature": ("planet", "graha", "saturn", "jupiter", "mars", "venus",
                         "mercury", "sun", "moon", "rahu", "ketu"),
}


def fallback_plan(question: str) -> tuple[dict, list[str]]:
    """Deterministic, widening fallback. Returns (plan_fields, notes)."""
    q = (question or "").lower()
    hits = [d for d, words in _FALLBACK_GLOSS.items()
            if any(w in q for w in words)]
    notes = [f"fallback matched domains: {hits or 'NONE'}"]
    if not hits:
        # Honest silence beats confident-wrong: nothing matched, so we do
        # NOT invent a domain and we do NOT dump the whole corpus.
        return {
            "domains": [],
            "houses": [],
            "whose_chart": "self",
            "time_scope": "none",
            "in_scope": False,
            "reasoning": ("Planner LLM failed and the deterministic fallback "
                          "matched no domain. Refusing rather than guessing."),
        }, notes + ["fallback produced NO domains -> refusal"]
    return {
        "domains": [d for d in DOMAINS if d in set(hits)],
        "houses": [],  # never guessed by the fallback -- houses need reasoning
        "whose_chart": "self",
        "time_scope": "none",
        "in_scope": True,
        "reasoning": ("Deterministic keyword fallback (planner LLM unavailable "
                      "or malformed). Houses NOT derived -- downstream must not "
                      "treat an empty house list as 'no houses relevant'."),
    }, notes


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------
def plan_question(
    question: str,
    *,
    llm: Optional[Callable[[str], str]] = None,
    log_path: Optional[str] = DECISION_LOG_PATH,
    history: Optional[list] = None,
) -> Plan:
    """Plan one question. Never raises for a bad LLM answer -- it falls
    back and stamps the plan. Raises PlannerError only for a caller error
    (empty question).
    """
    if not question or not question.strip():
        raise PlannerError("question is empty")

    call = llm if llm is not None else _default_llm
    # S147 conversation context: give the planner the recent thread so a
    # follow-up ("okay, any date after the 24th?") resolves into a self-contained
    # intent. The LLM sees history + question; the Plan still stores the ORIGINAL
    # question. Empty history -> byte-identical single-shot input.
    _ctx = conversation.render_history(history)
    _llm_input = f"{_ctx}\n\nCURRENT QUESTION:\n{question}" if _ctx else question
    raw_responses: list[str] = []
    all_errors: list[str] = []

    for attempt in range(1, _MAX_LLM_ATTEMPTS + 1):
        try:
            raw = call(_llm_input)
        except Exception as e:
            all_errors.append(f"attempt {attempt}: LLM call raised "
                              f"{type(e).__name__}: {e}")
            continue
        raw_responses.append(raw)
        fields, errors = parse_llm_plan(raw)
        if fields is not None:
            plan = Plan(
                question=question,
                source="llm" if attempt == 1 else "llm_retry",
                planner_fallback=False,
                validation_errors=all_errors,
                raw_responses=raw_responses,
                **fields,
            )
            _log_decision(plan, log_path)
            return plan
        all_errors.extend(f"attempt {attempt}: {e}" for e in errors)

    fields, notes = fallback_plan(question)
    plan = Plan(
        question=question,
        source="fallback",
        planner_fallback=True,
        validation_errors=all_errors + notes,
        raw_responses=raw_responses,
        **fields,
    )
    _log_decision(plan, log_path)
    return plan


def _log_decision(plan: Plan, log_path: Optional[str]) -> None:
    """Append-only decision log. A logging failure must never take down a
    live answer, so it is swallowed after being surfaced on the record.
    """
    if not log_path:
        return
    record = plan.to_dict()
    # raw responses can be long; keep the log readable but auditable
    record["raw_responses"] = [r[:2000] for r in record.get("raw_responses", [])]
    record["logged_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    try:
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except (OSError, ValueError, TypeError) as e:
        # surfaced, not silent -- but never fatal. ValueError covers embedded
        # NULs in a bad path; a logging problem must never lose an answer.
        print(f"[planner] WARNING: decision log write failed: {e}")


# ---------------------------------------------------------------------------
# Domain -> unit selection (the plan's consumer)
# ---------------------------------------------------------------------------
_TAGS_CACHE: dict[str, dict] = {}


def _load_domain_tags(path: str = DOMAIN_TAGS_PATH) -> dict:
    """The role-bearing domain-tag corpus the selectors read (S182 Phase 2).

    DEFAULT path -> the MERGED multi-book corpus (corpus_registry), with `roles`
    + `book_id` stamped on every unit/segment. With the MC flag off this is
    exactly data/domain_tags_bphs.json's segments/units plus a uniform
    roles=["reading"] stamp -- selection stays byte-identical, because every
    query includes `reading` (derive_query_roles) and every BPHS segment is
    reading.

    An EXPLICIT non-default path loads that ONE file (back-compat for callers /
    tests that pass tags_path=<fixture>), fail-safe-stamping roles=["reading"]
    on any segment/unit lacking them so the role gate is a no-op for a
    single-book fixture."""
    if path == DOMAIN_TAGS_PATH:
        try:
            return corpus_registry.load_merged_domain_tags()
        except corpus_registry.CorpusError as e:
            raise PlannerError(str(e)) from e
    if path not in _TAGS_CACHE:
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except OSError as e:
            raise PlannerError(f"cannot read domain tags at {path}: {e}") from e
        for coll in ("segments", "units"):
            for item in data.get(coll, []) or []:
                if not item.get("roles"):
                    item["roles"] = ["reading"]
        _TAGS_CACHE[path] = data
    return _TAGS_CACHE[path]


# --- content-role resolution (S182 Phase 2; see corpus_registry) ------------
def derive_query_roles(plan) -> list[str]:
    """The content roles a plan's question needs, resolved DETERMINISTICALLY
    from the plan -- the planner LLM never emits roles. Always includes
    `reading` (the natal corpus is the baseline AND the S124 fail-safe: never
    drop the primary reading corpus). Adds `muhurta` when the muhurta capability
    is routed. `compatibility` is NOT auto-derived yet: it is requested
    EXPLICITLY by a caller via build_from_plan(roles=...) -- the Ask planner
    stays reading-only, so a normal reading answer never loads the MC
    compatibility slice. OFF roles (remedy/prashna) are stripped by construction."""
    roles = {"reading"}
    caps = set(getattr(plan, "capabilities", None) or [])
    if "muhurta" in caps:
        roles.add("muhurta")
    return corpus_registry.strip_gated_roles(sorted(roles))


def _resolve_roles(plan, override) -> list[str]:
    """Final query roles for build_from_plan. An explicit caller `override`
    wins (always unioned with the fail-safe `reading`); otherwise DERIVE from
    the plan (capability-aware). OFF roles stripped either way. build_from_plan
    calls this once, stamps the result on `plan.roles`, and passes it down -- so
    the derivation happens in exactly one place."""
    if override:
        return corpus_registry.strip_gated_roles(sorted(set(override) | {"reading"}))
    return derive_query_roles(plan)


def _roles_for_selection(plan, override) -> list[str]:
    """Query roles for the SELECTORS (select_units / filter_segments_by_domain).
    Does NOT derive -- it reads an explicit `override` if given, else the roles
    already resolved onto `plan.roles` (build_from_plan sets this), else the
    fail-safe ["reading"]. Always includes `reading`; OFF roles stripped. This
    keeps a direct selector call consistent with whatever build_from_plan
    resolved, instead of silently re-deriving a different set."""
    base = set(override) if override else set(getattr(plan, "roles", None) or ["reading"])
    base.add("reading")
    return corpus_registry.strip_gated_roles(sorted(base))


def select_units(
    plan: Plan,
    *,
    tags_path: str = DOMAIN_TAGS_PATH,
    token_budget: int = DEFAULT_TOKEN_BUDGET,
    roles: Optional[list[str]] = None,
) -> UnitSelection:
    """Turn planned domains into chapter-index unit_ids.

    A unit is selected if ANY of the planned domains has at least one tagged
    segment in it AND the unit's content ROLE is among the query's roles
    (S182 Phase 2). Union over domains, never intersection -- widen when
    unsure. The role gate is the multi-book SCOPE router: with the MC book
    off (default) every unit is BPHS/`reading` and every query includes
    `reading`, so the gate passes everything and selection is unchanged.
    Order follows the corpus order in domain_tags, so payload document order
    is stable run to run.
    """
    tags = _load_domain_tags(tags_path)
    units = tags["units"]
    corpus_tokens = sum(u.get("tokens", 0) for u in units)
    want_roles = set(_roles_for_selection(plan, roles))

    selected: list[str] = []
    per_unit_tokens: dict[str, int] = {}
    per_domain_units: dict[str, list[str]] = {d: [] for d in plan.domains}

    for u in units:
        uid = u["unit_id"]
        u_roles = set(u.get("roles") or ["reading"])
        if not (u_roles & want_roles):
            continue
        per_domain = u.get("per_domain", {})
        hit_domains = [d for d in plan.domains
                       if per_domain.get(d, {}).get("segment_count", 0) > 0]
        if not hit_domains:
            continue
        selected.append(uid)
        per_unit_tokens[uid] = u.get("tokens", 0)
        for d in hit_domains:
            per_domain_units[d].append(uid)

    total = sum(per_unit_tokens.values())
    return UnitSelection(
        unit_ids=selected,
        approx_tokens=total,
        over_budget=total > token_budget,
        token_budget=token_budget,
        per_domain_units=per_domain_units,
        per_unit_tokens=per_unit_tokens,
        corpus_tokens=corpus_tokens,
    )


# ---------------------------------------------------------------------------
# Segment-level domain filter (the second half of selection)
# ---------------------------------------------------------------------------
# MEASURED FINDING (this session) that motivates this function:
#   Unit-level selection alone puts 37-48% of the corpus in the payload,
#   because a chapter is selected whole if ANY of its segments carries a
#   planned domain. The relation filter inside payload_builder then cuts
#   only 7-12% at that scale -- it is a WITHIN-CHAPTER tool, exactly as
#   S124 recorded, not a selector. Stacking the per-SEGMENT domain tags on
#   top cuts a further 22-46% (career 90,653 -> 48,589 approx-tokens,
#   37.4% -> 20.0% of corpus), and 0 of 1,129 segment ids failed to
#   resolve, so the tag artifact and payload_builder share one id scheme.
#
# FAIL-SAFE, per the S124 lock: a segment the tags do not know, carry no
# domain for, or mark `unfittable` is KEPT, never dropped. Only a segment
# positively tagged with domains that miss the plan entirely is dropped.
def filter_segments_by_domain(
    payload: dict,
    plan: Plan,
    *,
    tags_path: str = DOMAIN_TAGS_PATH,
    keep_segment_ids: frozenset = frozenset(),
    roles: Optional[list[str]] = None,
) -> dict:
    """Return a NEW payload with `kept` narrowed to the planned domains.

    Never mutates the input. Adds `domain_filter` stats and a per-segment
    `domain_drop_reason` so every drop is auditable.

    `keep_segment_ids` is the UNIFIED yoga criterion (S136): a segment carrying a
    FIRED yoga tag is kept here, in the same pass, exactly as a domain match is --
    yogas are a second tag namespace, not a separate bypass. Empty (the default)
    makes this a no-op, so the flag-off path is byte-identical.
    """
    if not plan.domains:
        return payload

    tags = _load_domain_tags(tags_path)
    seg_meta = {
        s["segment_id"]: (set(s.get("domains") or []), bool(s.get("unfittable")),
                          set(s.get("roles") or ["reading"]))
        for s in tags["segments"]
    }
    want = set(plan.domains)
    want_roles = set(_roles_for_selection(plan, roles))

    out = dict(payload)
    new_segments = []
    counts = {"kept_domain_match": 0, "kept_failsafe_untagged": 0,
              "kept_failsafe_unknown_id": 0, "dropped_domain_miss": 0,
              "dropped_role_miss": 0, "already_dropped": 0}
    tokens_before = 0
    tokens_after = 0

    for seg in payload.get("segments", []):
        s = dict(seg)
        if not s.get("kept"):
            counts["already_dropped"] += 1
            new_segments.append(s)
            continue
        tokens_before += s.get("tokens", 0)
        if s["segment_id"] in keep_segment_ids:
            counts["kept_yoga_tag"] = counts.get("kept_yoga_tag", 0) + 1
            s["domain_filter"] = "kept_yoga_tag"
            s["yoga_tag"] = True
            tokens_after += s.get("tokens", 0)
            new_segments.append(s)
            continue
        meta = seg_meta.get(s["segment_id"])
        # Role gate (S182 Phase 2) -- BEFORE the domain check. A segment whose
        # content role is outside the query's roles is dropped as scope, not
        # relevance (e.g. an MC `muhurta` page never loads for a `reading`
        # question). FAIL-SAFE: an unknown id has no stored role -> treated as
        # `reading`, and every query includes `reading`, so it passes here and
        # is kept below as failsafe_unknown_id (never silently role-dropped).
        seg_roles = meta[2] if meta else {"reading"}
        if not (seg_roles & want_roles):
            counts["dropped_role_miss"] += 1
            s["kept"] = False
            s["domain_filter"] = "dropped_role_miss"
            s["role_drop_reason"] = (
                f"roles {sorted(seg_roles)}, query wanted {sorted(want_roles)}")
            new_segments.append(s)
            continue
        if meta is None:
            counts["kept_failsafe_unknown_id"] += 1
            s["domain_filter"] = "failsafe_unknown_id"
        else:
            doms, unfittable, _seg_roles = meta
            if not doms or unfittable:
                counts["kept_failsafe_untagged"] += 1
                s["domain_filter"] = "failsafe_untagged"
            elif doms & want:
                counts["kept_domain_match"] += 1
                s["domain_filter"] = "domain_match"
            else:
                counts["dropped_domain_miss"] += 1
                s["kept"] = False
                s["domain_filter"] = "dropped_domain_miss"
                s["domain_drop_reason"] = (
                    f"tagged {sorted(doms)}, plan wanted {sorted(want)}")
                new_segments.append(s)
                continue
        tokens_after += s.get("tokens", 0)
        new_segments.append(s)

    out["segments"] = new_segments
    out["domain_filter"] = {
        "planned_domains": list(plan.domains),
        "query_roles": sorted(want_roles),
        "counts": counts,
        "segment_tokens_before": tokens_before,
        "segment_tokens_after": tokens_after,
        "segment_cut_pct": (
            round(100 * (1 - tokens_after / tokens_before), 2)
            if tokens_before else 0.0),
        "planner_version": PLANNER_VERSION,
    }
    return out


def split_payload_by_domain(
    payload: dict,
    plan: Plan,
    *,
    tags_path: str = DOMAIN_TAGS_PATH,
) -> dict:
    """Partition a domain-FILTERED payload into a SHARED block and per-domain
    blocks, for the breadth fan-out (S157 C1). Pure: never mutates `payload`,
    never calls an LLM, never drops a segment.

    WHY. The career-turn measurement (qa_capture 20261026T100754Z) showed the
    fail-safe / untagged segments ride EVERY domain selection -- a naive
    per-domain fan-out would re-pay that shared corpus once per domain, making it
    cost-negative. This split lets the orchestrator (C2) send the shared block
    ONCE as a stable prefix (prompt-cache-discounted on each per-domain call).

    THE RULE. A kept segment goes to BY_DOMAIN[d] iff it is a `domain_match`
    owned by EXACTLY ONE planned domain d. Everything else kept is SHARED:
      - fail-safe segments (untagged / unknown-id / unfittable) and yoga-tag
        segments -- kept for reasons orthogonal to the question's domains;
      - a segment whose tags hit >=2 planned domains (sending it to one domain's
        call would starve the others; the shared block carries it once);
      - every whole-chapter unit (carries no per-segment domain tag; these are
        the small irregular doctrine chapters passed intact, S124, which apply
        broadly by nature).
    FAIL-SAFE (S124): a segment we cannot confidently assign to one planned
    domain is SHARED -- never dropped, never guessed into a single domain.

    Args:
        payload: the output of `filter_segments_by_domain` (kept segments carry
            `domain_filter`). A raw/unfiltered payload also works: a segment with
            no `domain_filter` is treated as not-a-unique-match and goes SHARED.
        plan: read only for `plan.domains`.
        tags_path: domain-tag table (segment_id -> domains), same source the
            filter uses.

    Returns:
        {
          "shared":   {"segment_ids": [...], "unit_ids": [...], "tokens": int},
          "by_domain": {d: {"segment_ids": [...], "unit_ids": [...],
                            "tokens": int}, ...},   # unit_ids always [] today
          "stats": {"shared_tokens", "by_domain_tokens", "domains",
                    "shared_segment_count", "whole_unit_count"},
        }
        An empty `plan.domains` yields `by_domain == {}` and everything kept in
        SHARED (fan-out does not apply).
    """
    want = set(getattr(plan, "domains", None) or ())
    tags = _load_domain_tags(tags_path)
    seg_domains = {s["segment_id"]: set(s.get("domains") or [])
                   for s in tags.get("segments", [])}

    by_domain: dict[str, dict] = {
        d: {"segment_ids": [], "unit_ids": [], "tokens": 0} for d in want}
    shared_ids: list[str] = []
    shared_tokens = 0

    for seg in payload.get("segments", []):
        if not seg.get("kept"):
            continue
        sid = seg.get("segment_id")
        toks = seg.get("tokens", 0)
        owners = seg_domains.get(sid, set()) & want
        if seg.get("domain_filter") == "domain_match" and len(owners) == 1:
            d = next(iter(owners))
            by_domain[d]["segment_ids"].append(sid)
            by_domain[d]["tokens"] += toks
        else:
            shared_ids.append(sid)
            shared_tokens += toks

    # Whole-chapter units carry no per-segment tag -> SHARED (broad doctrine).
    unit_ids = [u.get("unit_id") for u in payload.get("units", [])
                if u.get("unit_id")]
    unit_tokens = sum(u.get("tokens", 0) for u in payload.get("units", []))
    shared_total = shared_tokens + unit_tokens

    return {
        "shared": {"segment_ids": shared_ids, "unit_ids": unit_ids,
                   "tokens": shared_total},
        "by_domain": by_domain,
        "stats": {
            "shared_tokens": shared_total,
            "by_domain_tokens": {d: by_domain[d]["tokens"] for d in by_domain},
            "domains": sorted(want),
            "shared_segment_count": len(shared_ids),
            "whole_unit_count": len(unit_ids),
        },
    }


def build_domain_subpayload(payload: dict, shared: dict, domain_block: dict) -> dict:
    """A payload carrying ONLY the shared block + one domain's verses, for a
    per-domain fan-out call (S157 C2). Shallow copy: reuses the segment/unit
    objects but builds NEW `segments`/`units` lists, so interpret_expert's
    `_verse_block` renders exactly `shared` + this domain and nothing else.
    Never mutates `payload`. A segment not kept upstream stays excluded even if
    its id appears in a block (defence in depth)."""
    keep_seg = (set(shared.get("segment_ids") or [])
                | set((domain_block or {}).get("segment_ids") or []))
    keep_unit = (set(shared.get("unit_ids") or [])
                 | set((domain_block or {}).get("unit_ids") or []))
    segs = [s for s in payload.get("segments", [])
            if s.get("kept") and s.get("segment_id") in keep_seg]
    units = [u for u in payload.get("units", [])
             if u.get("unit_id") in keep_unit]
    return {**payload, "segments": segs, "units": units}


def payload_tokens(payload: dict) -> int:
    """Approx tokens actually shipped to the interpreter: whole-chapter
    units plus every still-kept segment."""
    whole = sum(u.get("tokens", 0) for u in payload.get("units", []))
    kept = sum(s.get("tokens", 0) for s in payload.get("segments", [])
               if s.get("kept"))
    return whole + kept


def plan_and_build(
    question: str,
    chart_facts: dict,
    *,
    llm: Optional[Callable[[str], str]] = None,
    token_budget: int = DEFAULT_TOKEN_BUDGET,
    log_path: Optional[str] = DECISION_LOG_PATH,
    include_kp: bool = True,
) -> dict:
    """Full Planner stage, end to end.

    question -> plan -> unit selection -> payload_builder -> domain filter.
    Returns {plan, selection, payload, tokens, over_budget}. Does NOT call
    the Interpreter -- that is the next stage and stays separate.
    `include_kp=False` applies the birth-time gate (see build_from_plan).
    """
    plan = plan_question(question, llm=llm, log_path=log_path)
    return build_from_plan(plan, chart_facts, token_budget=token_budget,
                           include_kp=include_kp)


_YOGA_TAGS_CACHE: Optional[dict] = None


def _load_yoga_tags(path: str = YOGA_TAGS_PATH) -> dict:
    """Load and cache data/yoga_tags_bphs.json into {seg_map, keys}. seg_map is
    segment_id -> (unit_id, frozenset(yoga_keys)); keys is every yoga key the file
    uses. Empty structures on any failure so grounding degrades to a no-op, never
    raises. SAME segment->tags shape as domain_tags -- a yoga is a second tag
    namespace, not a separate mechanism."""
    global _YOGA_TAGS_CACHE
    if _YOGA_TAGS_CACHE is not None:
        return _YOGA_TAGS_CACHE
    seg_map: dict = {}
    keys: set = set()
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        for s in (data.get("segments") or []):
            sid = s.get("segment_id")
            if not sid:
                continue
            ks = frozenset(s.get("yogas") or [])
            seg_map[sid] = (s.get("unit_id"), ks)
            keys |= ks
    except Exception:  # noqa: BLE001 -- a missing/bad tag file costs grounding, never the answer
        seg_map, keys = {}, set()
    _YOGA_TAGS_CACHE = {"seg_map": seg_map, "keys": keys}
    return _YOGA_TAGS_CACHE


def _match_yoga_key(fired_id: str, keys) -> Optional[str]:
    """Resolve a fired detector id to the yoga TAG KEY that grounds it. Exact key
    first, then the family conventions the tag vocabulary uses: a key ending '_*'
    is a prefix, and 'kendra_trikona_family' covers every 'kendra_trikona_*' id.
    None for a parked / unmapped yoga."""
    if fired_id in keys:
        return fired_id
    for k in keys:
        if k.endswith("_*") and fired_id.startswith(k[:-1]):
            return k
    if fired_id.startswith("kendra_trikona_") and "kendra_trikona_family" in keys:
        return "kendra_trikona_family"
    return None


def _fired_yoga_keys(chart_facts: dict) -> set:
    """The yoga TAG KEYS the chart's FIRED yogas resolve to, read from
    chart_facts['yogas']['fired']. Parked/unmapped yogas resolve to nothing.
    Empty set on any shape problem -- a bad fact block must cost grounding, never
    selection."""
    try:
        keys = _load_yoga_tags()["keys"]
        if not keys:
            return set()
        fired = ((chart_facts.get("yogas") or {}).get("fired")) or []
        out: set = set()
        for row in fired:
            fid = row.get("id") if isinstance(row, dict) else None
            if not fid:
                continue
            k = _match_yoga_key(str(fid), keys)
            if k:
                out.add(k)
        return out
    except Exception:  # noqa: BLE001 -- grounding must never break selection
        return set()


def _yoga_tag_targets(fired_keys: set) -> tuple[set, set]:
    """(unit_ids, segment_ids) carrying any of the fired yoga tags -- the units to
    add to selection and the segments the domain filter must keep. Two empty sets
    when nothing fired."""
    if not fired_keys:
        return set(), set()
    seg_map = _load_yoga_tags()["seg_map"]
    units: set = set()
    segs: set = set()
    for sid, (uid, ks) in seg_map.items():
        if ks & fired_keys:
            segs.add(sid)
            if uid:
                units.add(uid)
    return units, segs


def build_from_plan(
    plan: Plan,
    chart_facts: dict,
    *,
    token_budget: int = DEFAULT_TOKEN_BUDGET,
    include_kp: bool = True,
    roles: Optional[list[str]] = None,
) -> dict:
    """Everything `plan_and_build` does AFTER the plan exists.

    S145 -- BIRTH-TIME GATE: `include_kp=False` drops every KP unit (unit_id
    prefix "kp_") from selection before the payload is built, so the interpreter
    sees BPHS/classical only. Rationale: KP's cuspal sub-lord flips with a 2-3
    minute birth-time error (documented KP weakness), so KP is unsafe when the
    user is not sure of their time to the minute. The UI asks that yes/no at
    birth-time entry and passes it here. Excluding KP also keeps the payload
    small (BPHS-only is always under the ceiling). Default True (time confident).

    Split out (S129) so a caller can interpose a step between planning and
    retrieval -- specifically `capability_gate.assess`, which narrows the
    plan's domains to those the current fact block can actually support
    before a single chapter is selected. `plan_and_build` is unchanged in
    behaviour and remains the entry point for every existing caller.
    """
    from agent.astro import payload_builder  # local: keeps import cost off CI

    if not plan.in_scope or not plan.domains:
        return {"plan": plan, "selection": None, "payload": None,
                "tokens": 0, "over_budget": False,
                "refused": True,
                "out_of_scope_kind": plan.out_of_scope_kind,
                "refused_at": ("out_of_scope" if not plan.in_scope
                               else "no_domains"),
                "refusal_reason": ("out of scope" if not plan.in_scope
                                   else "no domains planned")}

    # Content-role scope (S182 Phase 2). Resolved once here and threaded into
    # BOTH the unit selection and the segment filter so they agree. Also stamped
    # onto the plan for the trace. With the MC book off this is ["reading"] and
    # changes nothing.
    resolved_roles = _resolve_roles(plan, roles)
    plan.roles = resolved_roles

    selection = select_units(plan, token_budget=token_budget, roles=resolved_roles)

    # Fact-driven yoga grounding (Phase 2, S136), UNIFIED with domain selection.
    # OFF (default): fired_keys is empty, nothing is added, the payload is
    # byte-identical to pre-S136. ON: the chart's FIRED yogas resolve to tag keys,
    # their units join selection, and their segments are kept by the SAME domain
    # filter (keep_segment_ids) -- one selector, one filter, no bypass. If this
    # pushes over the ceiling the existing `refused` path fires (fail-safe).
    fired_keys = _fired_yoga_keys(chart_facts) if YOGA_AUGMENT_ENABLED else set()
    yoga_unit_ids, yoga_seg_ids = _yoga_tag_targets(fired_keys)

    unit_ids = list(selection.unit_ids)
    for uid in sorted(yoga_unit_ids):
        if uid not in unit_ids:
            unit_ids.append(uid)

    # BIRTH-TIME GATE (S145): drop KP units when the user is not sure of birth
    # time to the minute. KP is sub-lord/cusp based and flips on a 2-3 min error.
    kp_excluded: list[str] = []
    if not include_kp:
        kp_excluded = [u for u in unit_ids if u.startswith("kp_")]
        unit_ids = [u for u in unit_ids if not u.startswith("kp_")]

    payload = payload_builder.build_payload(chart_facts, unit_ids=unit_ids)
    payload = filter_segments_by_domain(payload, plan,
                                        keep_segment_ids=frozenset(yoga_seg_ids),
                                        roles=resolved_roles)
    tokens = payload_tokens(payload)
    exceeds = tokens > HARD_CONTEXT_CEILING
    est_real = int(tokens * APPROX_TO_REAL_RATIO)
    return {
        "plan": plan,
        "selection": selection,
        "payload": payload,
        "roles": resolved_roles,
        "birth_time_gate": {
            "include_kp": include_kp,
            "kp_units_excluded": sorted(kp_excluded),
        },
        "yoga_augment": {
            "enabled": YOGA_AUGMENT_ENABLED,
            "fired_keys": sorted(fired_keys),
            "units_added": sorted(yoga_unit_ids),
            "segments_kept": sorted(yoga_seg_ids),
        },
        "tokens": tokens,
        "estimated_real_tokens": est_real,
        "over_budget": tokens > token_budget,
        "exceeds_context": exceeds,
        "exceeds_tpm": est_real > INTERPRETER_TPM_LIMIT,
        "tpm_note": (
            f"~{est_real:,} real tokens exceeds the measured "
            f"{INTERPRETER_TPM_LIMIT:,} TPM cap; a gpt-4o call will 429. "
            f"Advisory only -- tier-specific, not a refusal."
        ) if est_real > INTERPRETER_TPM_LIMIT else None,
        "refused": exceeds,
        "refused_at": "payload_ceiling" if exceeds else None,
        "refusal_reason": (
            f"payload {tokens:,} approx-tokens (~{est_real:,} real) exceeds the "
            f"{HARD_CONTEXT_CEILING:,} approx ceiling "
            f"(~{int(HARD_CONTEXT_CEILING * APPROX_TO_REAL_RATIO):,} real), set below "
            f"the {REAL_INPUT_CAP:,}-token real input cap. NOT truncated -- "
            f"narrow the question or raise the ceiling deliberately."
        ) if exceeds else None,
    }
