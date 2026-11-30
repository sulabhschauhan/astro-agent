# Pipeline trace / logging — scope (S171)

## Verdict
We already have a full per-stage trace. Do NOT build a logging system from scratch
— that rebuilds `qa_capture`. Add three narrow things: a **structured sink**, a
**rollup**, and a **PII boundary**. Everything below reads the `trace` object the
pipeline already assembles; nothing new is instrumented.

## What exists today (audited S171)
- `pipeline.answer_question` builds a `result["trace"]` dict (pipeline.py L1557;
  thin traces on the refusal returns L1276/L1311/L1510) carrying every stage:
  plan-before-gate, plan-after-gate, gate verdict, unit_ids, per_domain_units,
  `domain_filter` keep/drop shares, tokens, over_budget, full timing ranking,
  interpreter model/usage/refused, silence-gate kept/dropped, verifiability ledger,
  composer, timings.
- `qa_capture.capture_turn(...)` (ON by default) renders that trace to
  `diagnostics/qa_capture/<utc>.md`, one block/turn, untruncated, incl. the exact
  fact-block the interpreter received. Fail-open. Called ONCE at `frontend/app.py:1771`
  (crash path: `capture_error`, L1807).
- `planner._log_decision` (planner.py L634) already writes `diagnostics/planner_decisions.jsonl`
  — `plan.to_dict()` + `logged_at`, append-only, fail-open. The one structured stream today (planner-only).

## Gaps (the real work)
1. The rich trace is human-prose Markdown, thrown away as a structured object — not queryable across runs.
2. No `run_id` joining the MD block, the planner JSONL row, and a future feedback record.
3. No PII boundary: qa_capture writes the full real chart (gitignored, correct) — one stream bundles telemetry with birth data. Blocks user-level logging.
4. No general rollup (only `verifiability_rollup.py`, one metric).

## Design

### Phase 0 — structured sink (leaf, read-only over the trace)
- New `agent/astro/trace_log.py`: `log_trace(run_id, question, result, chart_facts)` →
  appends ONE JSONL line to `diagnostics/trace/<YYYY-MM-DD>.jsonl`. Fail-open (qa_capture's posture).
- Hook at the SAME single site as capture_turn (`app.py:1771`), right after it.
- Mint `run_id = uuid4` once per answer in app.py; pass to BOTH capture_turn (stamp
  into the MD turn header) and log_trace → MD ↔ JSONL join.
- Also stamp `run_id` into `planner._log_decision`'s record (one added field; does
  not break the existing plan-diff replay).
- **Record = PII-free structural subset only:**
  `run_id, ts, chart_id (sha256 of birth tuple, truncated), question (user's own query text),
  plan_before_gate {domains, houses, time_scope, whose_chart}, plan_after_gate,
  gate_refused, dropped_domains, unit_ids, per_domain_units, segments_total, segments_kept,
  domain_filter {kept_domain_match, kept_failsafe_untagged, dropped_domain_miss, segment_cut_pct},
  approx_tokens, estimated_real_tokens, over_budget, model, usage {tokens, cost},
  interpreter_refused, ghost_citations, claims_kept, claims_dropped, silent_on_count,
  caught_miss_rate, timings{stage:sec}, fanout_triggered`.
  **Excluded: birth details, chart_facts dict, fact_block text, verse/corpus text.**

### Phase 1 — rollup
- `scripts/trace_rollup.py` over `diagnostics/trace/*.jsonl`: routing distribution,
  fail-safe-untagged share (under-tagging signal), over-budget rate, refusal rate,
  cost per stage, caught-miss trend. This is "in one go, see what's going wrong."

### Phase 2 — user-level (future, when user storage lands)
- Same schema + hashed `user_id` + a `feedback` field (thumbs/accept). The Phase-0
  PII boundary is what makes turning it on safe.

## Invariants (tie to existing law)
- Single source: render the `trace` object; never recompute or re-copy stage data
  into a second place (P-030; the exact rule qa_capture's docstring enforces with "imports nothing").
- Fail-open: telemetry never costs an answer.
- PII-free structural stream: no birth data, no verse text (extends the no-stored-chart posture + P-029).
- `run_id` is the join key across MD, JSONL, planner log, future feedback.
- One hook site (app.py), so refusal/crash paths are covered.

## Build order
Phase 0 (trace_log.py + run_id wiring in app.py + run_id into planner record) →
verify a real run writes a JSONL line → Phase 1 rollup. Phase 2 deferred.

## Open decision for Sulabh
Keep `planner_decisions.jsonl` as-is and just add `run_id` (recommended — doesn't
break the plan-diff replay), or retire it into the new stream? Recommend keep + add run_id.
