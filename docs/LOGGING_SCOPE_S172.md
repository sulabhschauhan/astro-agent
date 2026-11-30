# Identity + full-trace logging — scope (S172)

Extends `docs/LOGGING_SCOPE_S171.md` (Phase 0 sink + Phase 1 rollup already shipped).
This is Phase 2: canonical identity, user/chart model, and production-grade
capture at every step. Agreed with Sulabh S172 (8-agent roster run first).

## Verdict
Do NOT build an account system or re-instrument the pipeline. The per-stage
trace already exists (`result["trace"]`, rendered by `qa_capture` T2 + `trace_log`
T1). Phase 2 is four narrow things: (1) collapse chart identity to the ONE hash
already computed at answer time, (2) make every exit path — success, decline,
crash — a joinable log row, (3) add user feedback, (4) fold palm-reading capture
into the one scheme. Login/accounts stay deferred.

## Identity model (RESOLVED S172)
- **`user_id` (surrogate) OWNS one-or-more `chart_id`.** A user is the account
  holder (the asker); a chart is one individual's birth data. They are the same
  *to the user* (your account centres on your chart), NOT the same *key*.
- **Canonical `chart_id` = `fact_store.chart_identity_key(meta.jd_ut,
  meta.asc_lon_sidereal, exact)`** — already computed at `frontend/app.py:1728`
  as the fact-cache key. Everything that references "this chart" durably uses it.
  `chart_cache_key(name,place,...)` is demoted to an internal cache-filename key
  only (not used on the live answer path). `trace_log._chart_id`'s ad-hoc
  re-derivation is RETIRED — it must receive the canonical id, not invent one
  (P-030: one identity, one owner).
- **Why not chart==user (the overrule):** the birth hash is enumerable (unsafe as
  an auth anchor), mutable (a typo/exact-flag flip orphans data), and one person
  consults several charts (self + spouse + kids). Surrogate `user_id` is what
  makes "log in once, all my charts are here" possible.
- **Ayanamsa caveat (Ephemeris Auditor):** the key does not fold ayanamsa; safe
  while ayanamsa is a project constant. Fold it in if it ever becomes configurable.

## Storage (flat, keyed by chart_id — no per-user duplication)
| Logical table | Key | Mutable | Status |
|---|---|---|---|
| accounts | user_id (surrogate) | — | DEFERRED (login track) |
| charts | chart_id · owner_user_id (FK, nullable) · birth inputs · label | no | reserve the row |
| chart_facts_cache | chart_id · fact blob · schema_version | no | EXISTS = `fact_store` |
| chart_life_context | chart_id · marital_status · current_place · updated_at | yes | small add (optional this session) |
| runs (T1) | run_id · chart_id · user_id(nullable) · routing/cost/outcome · feedback | — | `trace_log`, extend |
| qa_content (T2) | run_id · question · answer · fact_block | — | `qa_capture` |

Facts are stored ONCE per chart, never per user. `user_id` appears in exactly one
place: `charts.owner_user_id`. Life-context (marital/city) is per-individual =
per chart_id, mutable; computed facts are immutable. Returning-user "we already
know your status" = `chart_life_context` keyed by chart_id — needs NO login.

## Full-trace logging (debug + improve, "miss nothing")
Two tiers, joined by `run_id`, stamped with code version, labelled by outcome,
tagged by event, segmentable by feedback.

- **T1 analytical** (`trace_log` JSONL, PII-free): every stage boundary as data —
  input flags, plan before/after gate, gate verdict, selection keep/drop + token
  size + over_budget, interpreter model/usage/cost/refused, verifier
  kept/dropped/silent_on/caught_miss, outcome, per-stage timings. `question`
  omitted or hashed here.
- **T2 content** (`qa_capture` MD, PII, gitignored): full question + answer +
  exact fact-block. The reconstruction surface; retained LONGER for bad runs.

### Gaps to close (the real work)
1. **Crash-invisibility [GAP, confirmed app.py:1760-1813].** `run_id` is minted
   AFTER `answer_question` (L1774) and `log_trace` runs only on success, so a
   crash produces NO run_id and NO T1 row — your worst failures are invisible to
   the queryable log. FIX: mint `run_id` BEFORE the `try`; write a T1 row on
   EVERY exit (success, `ChartFactsError`, `Exception`) with `outcome` set.
2. **`event` field** — `qa_turn` / `palm_reading` / `error`. Folds the
   palm-reading-generation event (today `_capture_dogfood_run`, upload-triggered,
   a DIFFERENT event the Q&A logs never see) into the one scheme. Do not delete
   dogfood capture — migrate it.
3. **`outcome` label** (derived): OK / DECLINED / GATE_REFUSED / OVER_BUDGET /
   INTERP_REFUSED / GHOST / ERROR. Makes "show the bad ones" a filter.
4. **Version stamp**: git SHA + pipeline/schema/corpus versions + model, so an old
   log is interpretable against the code that produced it.
5. **`feedback`** (the improvement signal): `st.feedback` per answer, 👍/👎 +
   optional reason, keyed on `run_id`, own sink, idempotent, fail-open. Rollup
   gains by-feedback / by-outcome / by-event cuts.
6. **`user_id`** reserved nullable; populated only when login lands.

### Capture flags (RESOLVED S172)
- Logging ALWAYS-ON by default; retire the `ASTRO_DOGFOOD_CAPTURE` opt-in; keep
  ONE emergency kill-switch. A log records what happened — only a *capture* flag
  is retired this way.
- **expert mode** = KEPT (default ON, switch retained). It is a *behaviour* flag
  (decides the answer) + the cited-claim revert path that keeps the citation test
  suite green (S141). Logging records which mode ran; it cannot replace the
  switch. Permanence = a later, feedback-data-driven decision, NOT cleanup.
- **ASTRO_PALM_ENABLED** = KEPT (default ON, switch retained). It is an *exposure*
  kill-switch (S72/S152), doubly needed with the gpt-4o→DeepSeek vision migration
  (deadline 14 Jan 2027). Default-on is not the same as hardcoded-on.

## Invariants (tie to existing law)
- Single identity, single owner (P-030): the canonical chart_id is computed once
  and passed; never re-derived in a second module.
- Fail-open: telemetry/feedback never costs an answer.
- PII boundary: T1 PII-free; T2 PII, gitignored, access-controlled, retained by value.
- `run_id` is the join key across T1 / T2 / planner log / feedback / palm event.
- Accelerant never a gate: the fact cache and all logging are read-through; a miss
  computes live.

## Build order (ONE task each; confirm between)
0. **Read-only identity probe** (CC, `LLM: none`) — confirm the 3 hashes diverge on
   a real cached chart + confirm canonical-id inputs present at the log site.
   [LIKELY redundant: app.py:1728 already proves the canonical id exists; run only
   if we want the divergence measured.]
1. `identity.py` leaf (or extend fact_store): `canonical_chart_id`; demote
   `chart_cache_key` docstring. + repoint `trace_log` to receive the id.
2. app.py: mint `run_id` before `try`; T1 row on every exit path; pass canonical id.
3. `trace_log` schema: `event`, `outcome`, version stamp, nullable `user_id`.
4. `feedback`: st.feedback + sink, idempotent, keyed on run_id.
5. Fold `_capture_dogfood_run` into `event=palm_reading`; retire the opt-in flag.
6. `trace_rollup`: by-feedback / by-outcome / by-event cuts.
7. (optional) `chart_life_context` persistence, chart_id-keyed.

## Deferred (own tracks, NOT this session)
- Login / accounts / `user_id` population / email+secret storage.
- SQLite migration + concurrency-safe writes + retention/rotation — GATED on
  multi-user (fixes the Windows concurrent-append corruption QA flagged).

## Open decisions — all RESOLVED S172
- Surrogate user_id ⊇ chart_id: ACCEPTED (Sulabh).
- Multi-chart per user: YES.
- Canonical derivation = computed (jd_ut+asc+exact): CONFIRMED.
- expert mode + palm: default ON, switch retained; permanence deferred to feedback data.
- Login: deferred.

## Build status — COMPLETE (S172, live-validated)
Steps 1–7 built, committed, tested (26 trace+life_context tests green), and
live-validated on a real run (question: "When will I get married?"):
- 1 canonical chart_id threading (trace_log stops re-deriving) — live row showed
  `chart_id=fecfe1a48656e908` (canonical, not the old derivation).
- 2 run_id-before-try + T1 row on every exit (crash-invisibility fix) + `log_error`.
- 3 schema: `event`, `outcome`, version stamp (`schema_version`; `git_sha` DEFERRED,
  null for now), nullable `user_id`.
- 4 feedback (`st.feedback`, keyed run_id, fail-open) — live `rating=up` row joined
  to its qa_turn; the rollup dedups re-clicks to one per run_id.
- 5 palm capture folded in (`event=palm_reading`), `ASTRO_DOGFOOD_CAPTURE` opt-in
  retired (always-on). Fires on the failure trigger dogfood already used; every
  clean palm run NOT covered (deferred — would touch the palm UI call sites).
- 6 rollup cuts: by-event / by-outcome / by-feedback (👎-by-outcome join); answer
  metrics over qa_turn only.
- 7 `life_context_store` (chart_id-keyed, merge-on-save) — marital status persists
  across visits, no login. Gitignored.
- COST: priced in app.py from `diagnostics/model_rates.json` via the canonical
  `compute_cost` (no invented rates); live run logged `cost_usd=0.1196`
  (service_tier="standard" assumed — flip to flex in `_compute_cost_usd` if the
  pipeline bills flex). git_sha stamp remains the only deferred field.
- EXPERT TOGGLE REMOVED from the sidebar (agreed): expert is the permanent default
  via `st.session_state.get("astro_expert_mode", True)`; cited-claim path stays the
  code-level revert + test anchor.

### Build-time decisions (not in the original design above)
- GHOST is a separate boolean, NOT an `outcome` value (an answer with a ghost is
  still an answer).
- `git_sha` deferred (avoids a subprocess in the frontend); schema_version +
  pipeline_version + model carry the version stamp meanwhile.
- cost priced at service_tier="standard" (matches the known ~$0.14/large-Q luna
  figure); confirm vs the OpenAI usage dashboard.

### Still open / observed (not blocking)
- Planner house-selection determinism: 2 fresh runs identical (`[2,7,8,11]`); close
  the park on a 3rd fresh-session confirmation.
- Over-inclusion: the marriage+timing_dasha payload was ~595k prompt tokens
  (3688 segments dropped off-domain vs 4070 kept) — LIVE FINDING #2 family, now
  measured per-run. Not addressed here.
- `usage.cost_usd` is populated by app.py as a fallback; the pipeline itself still
  doesn't price its calls (fine — the fallback covers it).
