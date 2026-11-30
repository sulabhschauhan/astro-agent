# CLAUDE.md Archive — S174 (Locked Decisions D-review application)

Verbatim text removed from or condensed in CLAUDE.md when the S174 D-review verdicts
(docs/LOCKED_DECISIONS_AUDIT.md section D) were applied. Nothing here is live doctrine;
the live one-line rules remain in CLAUDE.md. Preserved for the record per the de-bloat
convention (cf. CLAUDE_MD_ARCHIVE_S173.md).

---

## D1 — T4 locks (S65): UPDATE + CONDENSED (full original text)

The three S65 T4 entries were condensed to a single one-line rule in CLAUDE.md. The
"conversational LLM Q&A stays OUT per S23" rationale was DROPPED as dead (reversed by
S141, which made expert-mode Q&A the live answer path via `pipeline.answer_question`).
All other doctrine (ask()-quarantine, AstroSage verbatim, palm-RAG-only, display filter,
the three golden rings) is retained in the condensed entry.

- **T4 architecture** (Session 65) — AstroSage paragraph + palm reading are UPLOAD-TRIGGERED artifacts, never question-routed; calc_router / orchestrator / _VALID_DOMAINS / golden baseline untouched by all T4 work (sulabh_marriage_q10 KNOWN_GAP intentionally NOT closed). AstroSage paragraph is terminal-bare: displayed verbatim from parser output, no RAG, no LLM synthesis (S23 Path (c) verdict extends to it). RAG (Cheiro book-filtered) attaches to palm generation ONLY.
- **T4 golden semantics** (Session 65) — three rings: (1) deterministic envelope golden-tested as usual (extraction fixtures, prompt assembly, pure-Python output validators: disclaimer present / jargon blacklist absent / no dates-positions unsupported by provided context); (2) stubbed-LLM tests + harness rows (Stage 2 conftest-stub precedent — CI never asserts live prose); (3) human-rubric ratification artifact (S23-hardened rubric: citation-CONTENT accuracy, voice, no silent clause-dropping) IS this layer's frozen baseline.
- **T4 V1 boundaries** (Session 65) — astrologer.ask() QUARANTINED: frontend must not call it (conversational LLM Q&A stays OUT per S23); module retained for V1.1 Path (a) research only; app.py question path rewires to orchestrator.answer_question(). V1 palm reading = palm descriptions + Cheiro RAG only, one-shot, NEW module agent/interpretive/palm_reading.py (own system prompt; reuses DISCLAIMER + language/strict-context rules; no CQ/introduce/history); kundali×palm cross-verification deferred V1.1, gated on a lock-compliant deterministic chart-summary export (Parashara dissent logged: real capability cut). AstroSage display filter: Pratyantar + Lal Kitab sections extracted (parser UNCHANGED) but withheld at display layer.

---

## D2 — V1.5 Rule Engine Foundation (MOVED to Carry-Forward; Locked-Decisions copy removed)

Unratified proposal — it was a roadmap item sitting among ratified locks, and was already
duplicated in Carry-Forward / Open Items. The Carry-Forward entry was made self-contained
(4 gates + design pointer inlined) and the Locked-Decisions copy below was removed.

- **V1.5 Rule Engine Foundation phase EXISTS, gated on 4 prerequisites (proposed 2026-07-25, UNRATIFIED — no corroborating design-chat session found; not yet run through the 6-agent pass)** — generalizes the domain-assembler pattern before V2 scales 10x. Gate: (1) V1 shipped incl. palm UI gate, (2) Ashtottari wired, (3) D10+D7 built, (4) palm revisit decided. Design: `playbook_export/decisions/rule-engine-v1_5-design.md` (two-tier YAML/Python engine, ordinal confidence from 4 structured signals — no fabricated numerics, ChartContext v2 + signal-axis validator, rule-of-three schema derivation). Premature start = path (c) failure mode class. Scope refinement (2026-08-01, additive, gates unchanged): see that design doc's "Addendum 2026-08-01" — compound conditional doctrine is genuinely cross-chapter, a future extraction pass needs a cross-chapter linking step. Cheiro pilot (V1.1) is the validation gate for this approach before astrology-book application — see the V1.1 register's offline-verified-extraction pilot entry above for the reverse cross-link. GATES UNCHANGED BY THE PILOT: "not before V1 ships" and the rule-of-three (4th hand-coded domain, Ashtottari dasha, before generalizing) still apply to the GENERALIZED multi-domain assembler described in this entry — a single-domain Cheiro/palm pilot running is not the gate being satisfied; do not conflate "pilot running" with "V1.5 gates lifted."

---

## D3 — P2 order (RETIRED to archive; executed roadmap)

Every engine in the order is built: `transits/gochara.py`, `transits/sade_sati.py`,
`transits/muhurta_scorer.py`, `compatibility/ashtakoot.py`, `compatibility/mangal_dosha.py`,
`strength/shadbala_totals.py`, and D7/D10 (`_d7`/`_d10` in `vargas/divisional.py`). The
ordering no longer guides any open work, so it was removed from Locked Decisions.

- **P2 order** (locked) — Gochara → Sade Sati → Muhurta engine → Ashtakoot/Mangal dosha → Shadbala → D7 → D10 (demoted); P3+ deferred.
