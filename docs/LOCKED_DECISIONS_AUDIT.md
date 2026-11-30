# Locked Decisions audit (S173)

**Purpose:** relevance + size audit of CLAUDE.md's `## Locked Decisions` block (~60KB, ~50 active locks).
**Governance:** Claude recommends; **Sulabh ratifies.** Many locks are "ratified by Sulabh / do not
re-litigate," and several govern the retained **Path-A revert target** — none is retired without your OK.
**How to use:** mark each actionable item **KEEP / CONDENSE / UPDATE / RETIRE**. Claude then applies in one
commit: RETIRE → moved verbatim to `docs/CLAUDE_MD_ARCHIVE_S173.md` (reversible); CONDENSE → one-line rule
stays inline, justification → archive; UPDATE → fix the stale clause; KEEP → untouched.
**This file is a working doc** — delete after the decisions are applied.

Status at a glance: **~36 KEEP (live/foundational)**, **4 RETIRE candidates**, **5 UPDATE (factually stale)**,
**~10 CONDENSE opportunities**, **5 REVIEW (your call)**, **11 already-archived stubs (leave)**.

> **APPLIED S173:** Section **A (4 retired → archive)**, Section **B (5 updated in place)**, and Section **C
> (12 locks condensed to one-liners; S166+S167 longevity merged; full text → CLAUDE_MD_ARCHIVE_S173.md)** are DONE.
> **Section D (review) RESOLVED + APPLIED S174** — each of D1–D5 re-verified against live code, given a
> verdict, and ratified by Sulabh. Applied to CLAUDE.md: D1 condensed (Q-OUT premise dropped), D2 moved to
> Carry-Forward, D3 retired; D4/D5 KEEP (no change). Removed/condensed text -> docs/CLAUDE_MD_ARCHIVE_S174.md.

---

## A. RETIRE candidates — superseded, contradict current behavior (need your ratify)

- [ ] **A1 — "V1 scope — LLM-generated Q&A is OUT; AstroSage paragraph is the interpretive surface"**
  (no session tag; pre-S129). **SUPERSEDED** by **S129** (app.py cut over to Path B, the LLM answer path)
  **and S141** (expert-mode LLM answers are the live default, `expert=True`). This lock asserts the exact
  opposite of how the product now answers. → **RETIRE** (archive). *Evidence: S129 + S141 locks, both still live above it.*

- [ ] **A2 — "Router refuse-heavy posture" (S44)** — `calc_router.py` ≥2-keyword routing rules. Governs the
  **Path-A orchestrator**, which **S128/S129 took off the live path** ("Path A retained as revert target,
  no longer wired to any UI"). → **RETIRE to archive as revert-target doctrine** (not delete — Path A is the
  documented fallback).

- [ ] **A3 — "Dasha tier = payload property" (S49)** — Path-A `current_dasha` tiering. Same Path-A status as A2. → **RETIRE to archive.**

- [ ] **A4 — "Hybrid router" (S50) + "Golden harness STAGE2_VARIABLE tag" (S50)** — Path-A Stage-1/Stage-2
  routing + golden-harness variance tag. Same Path-A status. → **RETIRE to archive** (keep together).

> Note on A2–A4: these are *still true* of Path A; the question is whether Path-A operating doctrine belongs
> in the always-loaded file or in an archive the revert would consult. Recommend archive.

---

## B. UPDATE — a clause is factually stale (keep the lock, fix the clause)

- [ ] **B1 — ".se1 everywhere + sahams 21-confirmed/11-quarantined" (S162).** The **.se1 half is LIVE**. The
  **sahams half is stale**: S169 found sahams **COMPLETE (36 confirmed) + WIRED** into the fact block
  ("the '11 pending' item was STALE — do not re-raise"). → **UPDATE**: drop the "11 quarantined / not yet
  wired" clause, state sahams complete+wired (S169).

- [ ] **B2 — "INTERPRETER = gpt-5; SELECTION = the locked 16 domains" (S126).** The **16-domain selection is
  LIVE**. The **model clause is stale**: **S160** moved interpreter/planner/composer to **gpt-6-luna**
  (gpt-5 retiring 11 Dec 2026). → **UPDATE**: the model clause now points to S160; keep the selection doctrine.

- [ ] **B3 — "FIVE-STAGE PIPELINE IS THE FINAL ARCHITECTURE" (S125).** Carries an **S128 scope stamp** saying
  it's the TARGET and "not wired to app.py." **S129 wired it** (Path B is live). → **UPDATE**: the S128
  "not the live one" stamp is now false; mark Path B live.

- [ ] **B4 — "V1 ORDER: SELECTION BEFORE CALCULATIONS" (S125).** Premised on "16 calculation stubs" being
  unbuilt and selection gating 7/10 subjects. Many engines have since shipped (S152–S172). → **UPDATE or
  RETIRE** — likely a historical ordering, not a live constraint. *Needs a quick confirm of remaining stubs.*

- [ ] **B5 — "SELECTION IS THE OPEN V1 BLOCKER (not yet solved)" (S125).** Is selection still *the* open
  blocker after everything shipped since S125? → **UPDATE** the status, or **RETIRE** if resolved. *Your call /
  a code+log check.*

---

## C. CONDENSE — live but verbose; shorten to the one-line rule, justification → archive

- [ ] **C1 — Shipped-engine doctrine (5 locks):** Narayana+stronger_rasi (S153), Ashtottari (S155), Narayana
  Antardasa (S154), Friendship fact class (S152), Yogini MD (S152). All LIVE but each is a long shipped-feature
  writeup. → **CONDENSE** each to its one-line rule (what's locked + "do not reopen") + archive the detail.

- [ ] **C2 — S166+S167 longevity (two adjacent locks).** → **MERGE** into one longevity lock (params-only,
  never-a-number, built S167).

- [ ] **C3 — Palm S98 cluster:** Registry-single-source, Convergence-set-valued-untyped, Known-real-vision-gap,
  S98 method learnings, S98 parked list. All live palm doctrine but verbose. → **CONDENSE** the narrative,
  keep the rules.

- [ ] **C4 — The six S124 laws** (FAIL-TO-ZERO, FILTER-CENSUSES, SELECTION≠NARROWING, ADDRESS-BY-ORDINAL,
  CLOSED-VOCABULARY, MEASURE-CONCLUSIONS). All LIVE and already terse — **KEEP** as-is (listed here only so
  they're not mistaken for candidates).

---

## D. REVIEW — your judgment needed (RESOLVED S174 with codebase evidence; marks below are Claude's recommendation, you ratify)

> **D-review method (S174):** each item was re-verified against live code with scoped greps before a verdict.
> Verdict vocabulary matches A/B/C (**KEEP / CONDENSE / UPDATE / RETIRE**), plus **MOVE** (relocate, don't delete).

- [x] **(APPLIED S174)** **D1 — T4 architecture / T4 golden semantics / T4 V1 boundaries (S65).** T4 = AstroSage paragraph + palm
  upload artifacts. Palm was re-enabled (S125/S152); T4-V1-boundaries still cites "conversational LLM Q&A stays
  OUT per S23," which **S141 reversed**.
  → **VERDICT: UPDATE + CONDENSE (mixed live/stale, confirmed).** The artifact-trigger doctrine is LIVE but the
  Q-OUT premise is dead: `frontend/app.py:47` imports `answer_question` from `agent.astro.pipeline` (the LLM answer
  path), NOT `astrologer.ask`. `astrologer.ask` still exists (`agent/astrologer.py:80`) but is the quarantined,
  UI-unwired module exactly as the lock's own "ask() QUARANTINED" clause says — so the module-status half is
  accurate, only the "Q&A stays OUT" rationale is reversed by S141. Recommend: drop the "conversational Q&A OUT
  per S23" clause, keep the ask()-quarantine + AstroSage-verbatim + palm-RAG-only doctrine, and condense the three
  S65 T4 locks (architecture / golden-semantics / V1-boundaries) to their one-line rules; detail → archive.

- [x] **(APPLIED S174)** **D2 — V1.5 Rule Engine Foundation (proposed, UNRATIFIED).** Explicitly unratified, gated on 4
  prerequisites.
  → **VERDICT: MOVE to Carry-Forward (it's roadmap, not a lock).** Confirmed it is a proposal, not a ratified
  decision; the design doc it points at exists (`playbook_export/decisions/rule-engine-v1_5-design.md`). It is
  ALREADY duplicated in Carry-Forward / Open Items. Recommend: keep the single Carry-Forward entry (with its
  4-gate + design-doc pointer), remove the Locked-Decisions copy — a parked proposal does not belong among
  ratified locks. No content lost (Carry-Forward already holds it).

- [x] **(APPLIED S174)** **D3 — P2 order** (Gochara→Sade Sati→Muhurta→Ashtakoot/Mangal→Shadbala→D7→D10).
  → **VERDICT: RETIRE to archive (historical roadmap, fully executed).** Every engine in the order is built:
  `transits/gochara.py`, `transits/sade_sati.py`, `transits/muhurta_scorer.py`, `compatibility/ashtakoot.py`,
  `compatibility/mangal_dosha.py`, `strength/shadbala_totals.py`, and D7/D10 as `_d7`/`_d10` in
  `vargas/divisional.py:91,94` (registered `vargas/divisional.py:126`). The ordering no longer guides any open
  work. Recommend: archive as executed roadmap.

- [x] **(KEEP — no change S174)** **D4 — S123 "Known-intentional items no session should re-raise" list** (in the DESIGN-INTENT-FIRST
  section, not Locked Decisions).
  → **VERDICT: KEEP (load-bearing anti-re-raise guardrails).** These are not stale decisions; they are the
  do-not-re-raise fence that has repeatedly saved sessions from re-litigating settled parks. Spot-check holds:
  the anchor item — `agent/calculations/core/chart_d1.py` is a PERMANENT DELIBERATE stub — is literally stamped
  in the file (`core/chart_d1.py:5` "THIS STUB IS DELIBERATE AND PERMANENT. DO NOT IMPLEMENT IT."). No action
  now; a future prose-condense pass is optional, but the rules themselves stay. Durable.

- [x] **(KEEP — no change S174)** **D5 — Frontend surface: Streamlit sole surface through V1 AND V1.1 (S72).**
  → **VERDICT: KEEP (still holds).** `frontend/app.py:19` is `import streamlit as st`; no FastAPI/Flask surface
  in app.py. V1.1 has not shipped, so the "no new frontend surface before V1.1" constraint is still live. No
  action — durable until V1.1 ships.

### D summary (S174)
5 items audited. Verdicts: **2 KEEP (durable)** — D4, D5; **1 UPDATE+CONDENSE** — D1 (drop the reversed
"Q&A-OUT per S23" premise, keep ask()-quarantine + artifact doctrine); **1 MOVE** — D2 (to Carry-Forward, remove
the duplicate lock); **1 RETIRE** — D3 (executed roadmap → archive). **Nothing flagged as a genuine contradiction
needing your attention** beyond the already-known S141 reversal baked into D1. None is applied until you mark it.

---

## E. KEEP — live, foundational, load-bearing (no change)

Identity/telemetry (S172) · PAYLOAD-settled/do-not-re-raise (S172) · RAG-is-not-ChromaDB (S166) ·
longevity params/no-number (S166/S167) · KP significator weighting (S161) · models-off-dying/gpt-6-luna (S160) ·
runtime-dispatcher/capability-registry (S150) · dated-layer two tiers (S149) · crossing rate-bound (S148) ·
masa sankranti-count (S148) · masa instant-global/date-local (S148) · per-chart fact caching (S147) ·
conversation-context standing requirement (S147) · muhurta planner-flag (S147) · dated-facts-calculated-not-parsed
(S147) · timing=restate-not-build/expert-mode (S141) · timing-defaults-to-future (S152) · first/second-class
citation (S140) · chart-conditioned-selection-rejected (S140) · disjunction any_of (S139) · Path-B-is-the-answer-
path (S129) · dated-compose socket (S152) · Tiebreaker principle · Ephemeris consolidation / attribute-style swe
(S44/S52) · Palm human checkpoint (S65/S66) · Palm UI gate (S72) · one-call-per-feature (S81) · page-range gate
(S82) · self-grounding invariants (S119) · the six S124 laws · five-stage pipeline (S125, pending B3 fix) ·
palm-is-in-V1-complete (S125) · permissive-matcher-is-not-a-judge (S125) · never-size-from-approx_tokens (S125) ·
S122 process invariants · S98 method learnings.

**Already-archived stubs (11):** the `*[Archived S152 → …]*` pointers — leave untouched.

---

## Recommended first move
Apply **A (retire 4) + B (update 5)** — unambiguous supersessions and factual fixes, ~8–12KB out, zero risk to
a live rule. Then decide **C (condense)** and **D (review)** at your pace. Nothing here is applied until you mark it.
