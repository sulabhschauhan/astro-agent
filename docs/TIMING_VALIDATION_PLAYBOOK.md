# Timing-Ranker Validation Playbook (S188)

**Read this before touching timing-ranker accuracy.** It captures the method, the
tooling, the ground truth, and the findings-so-far so a new session does NOT re-derive
or re-test anything. Companion: `docs/TIER2_TRANSIT_REDESIGN.md` (transit conclusions),
memory `project_timing_ranker_validation`, SESSION_LOG S186-S188.

---

## 0. TL;DR — what is true right now

- The live timing ranker = **KP significators (tiered) + Shadbala capacity** core, plus
  per-domain enhancements that SURVIVED measurement: **Venus kāraka + D9 navāṃśa
  significators + house-priority {7>2>11} for marriage**, and **Saturn āyu-kāraka +
  house-priority {2>7>8} for longevity/death** (S190: D30 Trimsāṃśa was re-validated
  under the l2 aggregation on a 4×-larger sample and REMOVED — it no longer helps;
  longevity is D1-only varga). Children = D1-only (no enhancement helped). Career/
  education/divorce = base significator ranker only (enhancements untested).
- **Honest ceiling: chart-based event timing is near chance** (~1.3× on marriage
  strict-#1; mean-norm ranks ~0.57–0.63). No mechanism makes it an oracle. Fidelity,
  not truth. The base significator ranker already carries most of the signal; per-domain
  kāraka/varga are small, evidence-gated nudges.
- **Architecture is fundamental, not per-question:** one domain-neutral ranker + a few
  general signal engines + DECLARATIVE per-domain maps. Adding a domain is a data row +
  a measurement, never a new calculation. See §4.

---

## 1. The method (non-negotiable, from the S186/S187/S188 locks)

1. **Vetted source FIRST.** Pin every mechanism to a renowned source (book file:line or
   a labelled tradition) BEFORE coding. No hand-designed heuristics, no hardcoded magic
   numbers, no tuning a magnitude to rescue a lever.
2. **Measure BEFORE wiring.** Build the lever default-OFF; A/B it on the AA scorecard;
   wire ONLY if it clears the bar. So there is never production churn to revert.
3. **Success = RANK MOVEMENT, not thresholds** (§3). strict-#1/top-3 are too coarse
   (they mis-labelled the 7th-lord as a "reject" when it was a wash).
4. **No regression anywhere.** A lever is wired only if it helps its domain AND leaves
   every other domain + the reference charts byte-identical (prove with
   `probe_factblock_diff.py`, §5) and the offline suite green.
5. **Evidence over assumption, per domain.** Domains DIFFER — Venus+D9 helped marriage,
   Jupiter+D7 did NOT help children. Measure each; don't assume the recipe transfers.
6. **Default-off = byte-identical.** Every new ranker input defaults to neutral so an
   absent fact leaves scoring unchanged (the karaka/varga params all do this).
7. **N=1 is NEVER a tuning target.** Validate on the AA sample; checking the pilot's own
   chart is diagnostic only. Real birth data (pilot's DOB, marriage date) is NEVER
   committed — see §6.

---

## 2. Vetted source citations (so you don't re-research)

- **BPHS-1 (R.Santhanam)** `data/progress/BPHS - 1 RSanthanam.json` ~entry #1228:
  "the 5th from **Jupiter**, the 7th from **Venus**, and both the 8th & 12th from
  **Saturn** stand for **offspring, spouse and death** respectively… the lord is equally
  important." → the natural kāraka per matter + "judge from the kāraka's frame too."
- **Phaladeepika (Mantreśvara)** `data/progress/Phaladeepika 2nd Ed. 1950 ... .json`
  Adhyāya X, Śloka 14 (~entry #144): marriage is declared in the **dasā of the stronger
  of {the 7th-lord's rāsi/navāṃśa lords} and {Venus, the Moon}** → Venus is a co-equal
  marriage TIMER (independent of house count); the navāṃśa (D9) matters for marriage.
- **KP cuspal sub-lord promise rule** (measured not-viable as a gate, S188) — KP Readers
  `data/pdfs/krishnamurti-padhdhati-vol-3-english/docuri.com_6-kp-readers_djvu.txt`
  l.4128-4156. See the S188 Locked Decision; do not re-propose a deterministic promise
  gate (24% false-negatives on real events).
- **Shodashavarga** (which divisional governs which matter): PVR "Vedic Astrology" Ch.7;
  BPHS Ch.6-7 — D9 marriage, D10 career, D7 children, D30 Trimsāṃśa arishta/misfortune,
  D4 property, D24 education, etc. (see `agent/calculations/vargas/divisional.py` docstring).

---

## 3. The success metric (standing, per Sulabh S188)

Judge a lever by the TRUE (containing) antardasha's RANK MOVEMENT, not strict-#1/top-3:
- **mean-norm** = mean of (rank / N) in-horizon, 0 = best, 1 = worst — LOWER is better.
- **MRR** = mean of (1 / rank) — HIGHER is better (rewards moving toward #1).
- **paired better/worse/same** vs the comparison config (per-event).
- Also report **full-lifetime** mean-norm (over all ~50-80 windows) — but the IN-HORIZON
  (as_of = event date, +5y) metric is the realistic serving measure; prefer it.
Wire a lever only if it improves mean-norm AND MRR in-horizon with net-positive paired
and no full-rank regression. The scorecard (`run_adb_scorecard.py`) now leads with these.

---

## 4. Architecture — how to add a domain or lever (fundamental, not per-question)

**Engines (general, built once, reused by every domain):** `agent/astro/timing_ranker.py`
(domain-neutral; params: `target_houses`, `karaka`, `extra_significations`, plus S161
tiers + S186 Shadbala); `agent/calculations/kp/significator_engine.py` (D1 KP
significators); `agent/calculations/kp/varga_significators.py` (S188 — KP significators
in ANY divisional, whole-sign occupant/owner); `shadbala`, `transit_facts`.

**Per-domain DATA (declarative maps in `agent/astro/house_roles.py`):**
- `DOMAIN_ROLES` — per-domain house-priority weights: `{marriage: {7:1,2:.75,11:.5} (S189), longevity: {2:1,7:.75,8:.5} (S190)}`; unmapped domain → all-1.0 flat. S191: POSITIVE-ORDINAL-ONLY (no zeros). POLARITY (promoter vs obstacle) is the PLANNER's job — `plan.houses` = promoters (the ranker's only input), `plan.obstacle_houses` = examined-but-against (excluded → 0 by absence, never a zero-weight). This is why there is no per-domain negation table and why divorce needs no `SEPARATION_ROLES`.
- `DOMAIN_KARAKA` — natural kāraka planet(s): `{marriage: Venus, longevity: Saturn}`.
- `DOMAIN_VARGA` — the matter's divisional: `{marriage: D9, career: D10}` (S190: longevity D30 removed; S192: career D10 added).
- `karaka_for(domains)` / `varga_for(domains)` return the union for the planned domains;
  None for unmapped domains → ranker byte-identical.

**The pipeline** (`agent/astro/pipeline.py`, ~line 1457) calls
`house_roles.weighted_targets` + `karaka_for` + `varga_for`
(→ `varga_significator_facts.merge_varga_significations`) and passes them to
`build_timing_ranking`. **Adding/validating a domain lever = a map row + a measurement.
No new calculation. The BASE ranker already answers any domain the planner emits houses
for, with zero build.**

---

## 5. The toolchain (`diagnostics/adb/`, all measure-only, offline, $0)

Run `python diagnostics/adb/<probe>.py`. Reports write to `diagnostics/runs/<ts>_*.md`.

- `adb_ingest.py` — parse an ADB export (XML/JSON) OR the hand-compiled native format
  (`load_any`); `DOMAIN_HOUSES`, `DOMAIN_KARAKA` (diag copy), sevcode map. Coord parser.
- `adb_chart.py` — build a chart via the PRODUCTION path from local date/time + lat/lon
  (geocoding bypassed); `cross_check` oracle: converts ADB's TROPICAL Sun/Moon/Asc to
  sidereal (via ayanamsa) and QUARANTINES charts that disagree (catches historical
  local-mean-time + math errors).
- `public_figures.json` — **39 AA/A public figures** (Wikipedia event dates + Astrotheme
  ratings), 158 dated events; the committable ground truth (like `scripts/adb_charts.py`).
- `run_adb_scorecard.py [export] [--karaka]` — the per-domain scorecard; leads with
  mean-norm + MRR (§3). Use `--karaka` to include the live kāraka/varga wiring.
- Lever A/Bs (the "measure before wiring" probes, reusable templates):
  `varga_ab.py` (D9/D7), `house_lord_ab.py` (7th/8th-lord), `moon_karaka_ab.py`,
  `vivaha_saham_ab.py`, `combo_ab.py` (combinations + a Sulabh diagnostic),
  `rank_metrics_ab.py` (marriage, rank-movement), `children_rank_ab.py`,
  `death_rank_ab.py`, `marriage_lifecycle.py`, `age_guard_ab.py`.
- `../capture_net/adb_export_260911.xsd.xml` — the ADB export schema (format 260911).
- **GUARD:** `scripts/probe_factblock_diff.py` — renders the full interpreter-visible
  deterministic surface across the reference+AA charts; must stay IDENTICAL (modulo the
  5-year horizon date) for a zero-impact change, and show ONLY the intended domain's
  ranking sections for a wired lever. It MIRRORS the live wiring (KIND_KARAKA, KIND_VARGA)
  — keep it in sync when you wire a new lever. Baseline `diagnostics/factblock_baseline.txt`
  is gitignored/chart-derived; regenerate with `--save-baseline`.

---

## 6. Ground truth + privacy

- Public figures (`public_figures.json`) are PUBLIC data → committable (like adb_charts).
- A real ADB export is license-restricted → data files stay LOCAL/gitignored
  (`diagnostics/adb/_local/`, `*.local.*`). The adapter code + synthetic fixture are
  committed. The free sample loads but is distribution-restricted (local use only).
- **The pilot's real birth data / marriage date is NEVER committed.** `expert_pilot.py`
  (SULABH) is local/gitignored; probes take the date as a CLI arg; reports persist the
  aggregate only. (The auto-mode classifier will block a commit that leaks it — heed it.)
- The cross-check oracle validates our chart math against ADB's own positions; ~12/17 of
  the free sample passed, the rest were historical local-mean-time charts (correctly
  quarantined). jd_ut matched ADB exactly on modern charts (our timezone resolution is
  right).

---

## 7. FINDINGS LEDGER — do NOT re-test these (S188)

Metric = in-horizon rank movement on the 39-chart AA sample unless noted.

| domain | lever | result | decision |
|---|---|---|---|
| marriage | Venus kāraka | mean-norm 0.650→0.615, MRR 0.485→0.512 | ✅ WIRED |
| marriage | D9 navāṃśa significators | mean-norm 0.615→0.595, MRR 0.512→0.546; strict#1 27→32% | ✅ WIRED |
| marriage | Moon secondary kāraka | strict#1 32→29%; mean-norm/MRR worse | ✗ rejected |
| marriage | 7th-lord-as-timer | WASH (mean-norm 0.583 better, but MRR/full worse, paired 5/8) | ✗ not wired |
| marriage | Vivaha Sahama lord | strict#1 32→25%, both metrics worse | ✗ rejected |
| marriage | ALL combined | strict#1 32→23% (worst); dilution compounds | ✗ rejected |
| marriage | deterministic age gate | unsourced + hurts; age stays in interpreter (S185) | ✗ rejected |
| children | Jupiter kāraka | mean-norm 0.593→0.613, MRR 0.572→0.543 (worse) | ✗ not wired |
| children | D7 saptāṃśa | in-horizon worse (helps full only) | ✗ not wired |
| children | — | D1-only is best (children is the strongest base domain) | D1-only |
| marriage | house-priority {7>2>11} | mean-norm 0.520→0.511, MRR 0.080→0.086, 0 false-silence | ✅ WIRED (S189) |
| longevity/death | Saturn āyu-kāraka | plausible mean-norm 0.524→0.488 (N=58 under l2) | ✅ WIRED |
| longevity/death | house-priority {2>7>8} | plausible mean-norm 0.524→0.507 base / 0.488→0.477 +Saturn, paired ~2.3:1, 0 false-silence (N=58) | ✅ WIRED (S190) |
| longevity/death | D30 Trimsāṃśa significators | S188 win (N=14, SUM) did NOT survive l2 on N=58: +Saturn→+Saturn+D30 paired 16/28, identical mean-norm | ✗ REMOVED (S190) |
| longevity/death | 22nd-drekkana lord | paired 12/32; interpretive selection-of-weakest, not an additive timer (→corpus, S161) | ✗ rejected (S190) |
| longevity/death | D3 Drekkana | helps but noisier (paired 4/3), weaker-sourced | ✗ not wired |
| career | D10 Dasāṃśa varga | ASCENSION subset N=18: mean-norm 0.448→0.399, paired 7/6, 0 false-silence | ✅ WIRED (S192) |
| career | house-priority {10>11>6>2} or {10>6>11>2} | both WORSE than flat (0.448→0.48/0.50); the 4 KP houses co-fire | ✗ rejected (S192) |
| career | Sun karaka | paired 2/14 — harmful | ✗ rejected (S192) |
| career | Saturn karaka | aggregate better but paired 6/10 net-negative | ✗ rejected (S192) |
| cuspal sub-lord | promise GATE | 24% false-negatives on real events; career saturated | ✗ not viable (S188 lock) |
| ALL (significator engine) | Parāśari-adds-signal blend (occ+lord+aspect, where KP silent) | marriage N=109 + death N=58: null-to-NEGATIVE, paired net-worse in every cell, all bootstrap CIs span 0; worse as the add strengthens (breadth dilution, the S189 anti-signal). Researched first: no documented gain, KP/Parāśari use different house systems | ✗ rejected (S192) |
| ALL (significator engine) | Four-Step strong-significator ELIMINATION (prune to tier≤K; Gondhalekar / Ruling Planets) | N=92 charts: event hit-rate & random base-rate fall in LOCKSTEP as K tightens → saturation lift never rises above the K=4 control (ALL −0.03→−0.05→−0.06→−0.02); false-silence EXPLODES 65→215; plausible-set ranking flat for marriage, WORSE for death. Dominates the per-house-conditional variant; Ruling Planets ≠ a natal dasha ranker. Saturation is STRUCTURAL — narrowing is not the lever | ✗ rejected (S193) |
| divorce/separation | planner promoter houses [6,12] | S191: FIXED the reachability gap — planner now emits 6,12 (12th-/6th-from-7th) as promoters for a dissolution question; house_roles no longer zeroes them | ✅ REACHABLE (S191); base ranker. D9/Venus/{12>6} = optional Phase-2, measure-first (N=14) |

Running marriage strict-#1: 25% (raw) → 27% (kāraka) → 32% (+D9). Death plausible
mean-norm (N=58, l2): 0.524 (D1) → 0.488 (Saturn kāraka) → 0.477 (+house-priority {2>7>8});
D30 tested here and dropped. RE-CONFIRMED at N=72 (S193): 0.510 (D1) → 0.480 (live levers),
priority paired ~2:1, 0 false-silence — same direction, CIs still span 0 (structural ceiling).
NOTE: the old pre-l2 death mean-norm figures (0.731→0.632→0.571, N=14) are SUPERSEDED — they
were under the additive SUM on a 4× smaller sample.

**General rule learned:** piling MORE prime-timer PLANETS onto the kāraka set dilutes the
true window's edge (every extra one regressed marriage). The two kinds of lever that CAN
help are the natural kāraka (ONE planet) and the matter's VARGA significators — and only
where the base D1 ranker is weak for that domain (marriage/death yes; children no).

---

## 8. Open items (for a new session)

- **DE-SATURATION PROBE — DONE (S193, `foursteps_desaturation_probe.py`): REJECTED.**
  The S192 audit found the KP significator SATURATED (event AD-lord signifies the domain
  0.79 vs random 0.81, lift −0.03). The source-backed fix (Four-Step Theory / Ruling
  Planets strong-significator ELIMINATION) was MEASURED on 92 charts: pruning each
  planet's significations to tier≤K drops event hit-rate and base-rate in LOCKSTEP, so the
  lift NEVER rises above the no-prune control (it worsens); false-silence explodes 65→215
  (K=4→K=1); plausible-set ranking stays flat (marriage) or gets worse (death). Saturation
  is STRUCTURAL — narrowing the significator is NOT the lever. See the ledger row + SESSION_LOG
  S193. Do NOT re-propose significator pruning (global cutoff, per-house conditional, or
  Ruling-Planets) without a genuinely NEW mechanism class + a positive, zero-false-silence
  measurement. The next real lever is NOT in the significator-breadth layer.
- **LONGEVITY-BAND validation DONE (S192, `longevity_band_validate.py`): no signal.**
  Computed longevity-strength signals do not predict real age-at-death on the 58 AA
  charts (composite r=−0.107); empirically confirms the S166/S167 no-number lock. Do not
  re-propose a lifespan number/band. (Full three-pairs still deferred; it builds on the
  same signal-less ingredients.)
- **Grow death N — DONE to 72 (S193, was 58).** +14 AA/A deceased public figures added to
  `public_figures.json` (research-subagent batch, all 14 cross-check-validated; 2 candidates
  dropped on Ascendant mismatch). Re-measured: the death levers (Saturn kāraka, house-priority
  {2>7>8}) STILL HOLD at N=72 (plausible mean-norm base 0.510 → live 0.480; priority paired
  ~2:1; 0 false-silence) — the grown N FIRMS the read, the near-chance ceiling is intact.
  Can grow further (retry the Astrotheme-IP-blocked batch: MLK, Mercury, George Michael,
  Clift, Harlow, Flynn, Power, Princess Margaret) but it will not move the structural ceiling.
- **Google-Form crowdsource** — a questionnaire is drafted (first-hand event data,
  privacy/consent, local-only) for real users; see SESSION_LOG S188. NOT built — it collects
  real-user PII, so deploying it is Sulabh's call (flagged S193), not a session's.
- **DIVORCE/SEPARATION — FIXED ARCHITECTURALLY (S191), reachable now.** The gap was
  planner routing, not a ranker lever: a separation question routes to the `marriage`
  domain (no `divorce` domain in the closed-16; corpus is fine — KP separation doctrine
  is tagged `marriage`, BPHS has none), but the planner emitted the FORMATION houses
  [2,7,8,11] and `MARRIAGE_ROLES` zeroed house 6. Fixed by the S191 polarity split (see
  that Locked Decision): the planner emits PROMOTERS in `plan.houses` (for dissolution:
  6 = 12th-from-7th, 12 = 6th-from-7th, via bhavat-bhavam) and obstacles in
  `plan.obstacle_houses`; the role maps dropped every zero, so 6/12 reach the ranker at
  flat promotion. Live-verified (divorce→[6,7,12]; "will it last"→not flipped;
  "remarry"→formation). Base significator ranker serves it; no `SEPARATION_ROLES` map
  and no invented 6-vs-12 order. OPTIONAL Phase-2 (measure-first, N=14, low priority): a
  `{12>6}` priority and/or D9 for the dissolution intent — needs an intent signal to
  `house_roles` (the `obstacle_houses` field is the hook) + an honest plausible-set A/B;
  re-measure on [6,7,12] (the harness used [6,12]).
- **CAREER — DONE (S192).** D10 Dasāṃśa wired; house-priority + karaka measured-and-rejected
  (see ledger). Measured only on the clean ASCENSION subset (N=18) because the AA "career"
  events are confounded (ascension / lagging award / debut / resignation).
- **EDUCATION (D24) — remaining, but check measurability FIRST.** The AA sample has only
  ~2 education events, likely too few for an honest A/B; vet the source (D24 Chaturvimsamsa
  is the education/learning divisional) but do not wire on a sub-threshold N — grow the
  event set or defer.
- **Marriage QUALITY / breakup-descriptive** questions are a DIFFERENT path (interpreter
  + fact block, which already carries D1 7th-house + 7th-cusp sublord + D9 placements +
  corpus). The timing work does NOT touch them, and they have NO validation oracle
  (unmeasurable) — do not conflate with timing accuracy.
- **Interpretation has no oracle.** Only event TIMING and chart MATH are validatable.

---

## 9. DOMAIN-IMPROVEMENT METHOD (S189) — the reusable skill

Apply this to each domain, one at a time. It is the combined discipline of S186–S189:
**every weight/mechanism is reasoned from MEANING, vetted from a renowned SOURCE,
validated by MEASUREMENT, and only then wired — never a random or assumed number.**
Do not skip a step; do not re-order so that measurement precedes sourcing.

**Step 0 — Honest success measure (do this first, every time).**
Rank the true (containing) window ONLY among the AGE-PLAUSIBLE windows for that matter
(the set the interpreter keeps — e.g. marriage 16–75), against a PROPER per-event chance
baseline (mean-norm chance = (N+1)/2N; MRR chance = H_N/N), with a BOOTSTRAP 95% CI, and
track FALSE-SILENCE (true window dropped from the ranking). Tool: `eval_plausible.py`.
The age filter lives in the EVALUATOR (mirroring the interpreter, S185), NEVER in the
ranker. The old full-lifetime and `[event,+5y]` metrics are both wrong (infancy/old-age
pollution; circular forward-only) — do not use them to judge a fix.

**Step 1 — White-box WHERE the true window is buried** (`whitebox_*.py`): dump the per-
window score decomposition on the charts where the true window ranks mid-pack; name the
mechanism (breadth? node gap? wrong house set? tier?). Diagnose the LAYER (data / base-
calc / ranking) before proposing anything.

**Step 2 — VETTED SOURCE for the levers**, quoted with book:line: the matter's HOUSES
(KP-P3 l.740 gives the principal house per domain), its KARAKA (BPHS-1 ~#1228), its
VARGA (BPHS Ch.6-7 / PVR Ch.7). No lever without a cited source.

**Step 3 — Reason the ORDER from the house MEANINGS** (not assumed). The houses of a
domain are NOT co-equal: identify the PRINCIPAL (the event itself), then rank supports by
how SPECIFIC each is to the matter vs how GENERIC (e.g. marriage: 7th union > 2nd family-
set-up (specific) > 11th fulfilment-of-desire (generic)). Record the reasoning. If two
houses can't be ordered from meaning + source, leave them equal — do not invent an order.

**Step 4 — Encode as ordinals, combine correctly.** House-priority and significator tier
are BOTH ordinals on the ratified 0.25-step ladder (S161) — the ORDER is sourced/reasoned,
the STEP is a convention (label it so; never fit it to events). Combine house_weight ×
tier_strength per connection, aggregated with **l2 (root-sum-of-squares)**, NOT sum (sum
rewards breadth → anti-signal) and NOT max (max discards genuine multi-strength →
degenerate/chronological). l2 lets a strong lower-house cross a weak principal, keeps the
principal-alone above a support-pair, and dampens scattered weak breadth.

**Step 5 — MEASURE flat-vs-proposed on the AA sample BEFORE wiring** (bootstrap CI +
false-silence; `house_priority_ab.py` is the template). A lever is wired ONLY if it helps
(or is a source-correctness fix that is metric-neutral) AND regresses no other domain
significantly AND causes ZERO false-silence.

**Step 6 — Wire in-place, no flags in production.** Measurement flags are scaffolding; the
final code is a direct edit to the existing module (ranker aggregation, `significator_engine`,
or a `house_roles` row). No new production files. Update pinned tests with justification;
run `probe_factblock_diff.py` (intended diffs) + the offline suite.

**Step 7 — Keep genuinely-fuzzy doctrine in the INTERPRETER.** If a priority/order is not
sourced-and-quantifiable (contested, lens-dependent, or only an ordinal with no clean sub-
rank), it belongs in the corpus/interpreter (S161), NOT in an invented weight.

**Standing truths carried forward:** the interpreter is RANKER-LED for timing SELECTION
(S189) — so a correct ranker reaches the answer, and a wrong one does too; fidelity (a
chart computed faithfully to the sources) is the goal, measured by no-regression +
no-false-silence, not by beating chance.
