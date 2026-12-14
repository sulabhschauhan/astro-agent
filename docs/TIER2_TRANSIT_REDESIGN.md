# Tier 2 — Transit Sub-Model Redesign (SCOPING, not built)

**Status:** CONCLUDED S187 — transit-as-window-ranker is NOT viable; keep the
significator+capacity core. The scope below is retained as the record of what was
considered and why it was dropped. Do NOT re-open the transit ranker redesign
without a NEW vetted mechanism and a measurement that beats its base rate.

## 0. OUTCOME (S187 — measured, concluded; read this first)

Two vetted transit mechanisms were measured on the AA N=10 sample with a null model
(event date vs 40 random dates/chart). BOTH failed to discriminate:

- **KP star-agreement** (`scripts/probe_kp_agreement.py`): event vs random ~identical
  (mean agreeing-bodies 7.41 vs 7.31; P(any)=1.00 both). The KP significator table is
  so broad that a timer is in a significator's star at almost any date — near-saturated.
  Its only narrower (sub-lord) is a PROMISE gate per the S186 lock, not a ranker.
- **Ashtakavarga transit favourability** (`scripts/probe_av_transit.py`): slow-planet
  SAV and FAVORABLE-rate at events ~= random (ALL lift −0.55 SAV, −0.05 fav; career
  even went the wrong way). And PVR's own constraint (quoted in `av_transit_scorer`)
  says AV transit "can only be used to fine-tune a prediction to a few days" — a
  day-scale tool, never a multi-year WINDOW ranker. We were misusing it.

**Conclusion:** at the window/date granularity we can compute, transit does not add a
discriminating signal — consistent with doctrine (transit is a subordinate, day-scale
fine-tuner nested in the dasha). The honest ranker is the **significator (KP tiers) +
Shadbala capacity** core; W_ACT/W_JUP stay as minimal corroboration (the S187 ablation
showed W_ACT still helps DEATH). The Saturn-return bonus (W_RET) was removed (Tier 1,
commit f5c771a). No further transit scoring is wired. Honest ceiling: marriage/career
timing stays modest; death is sharpest; there is no interpretation oracle.

**CUSPAL SUB-LORD PROMISE/DENIAL GATE — MEASURED NOT VIABLE, S188.** The S187 backlog
item was measured before building (`scripts/probe_cuspal_promise.py` + report, AA N=10)
and dropped: the strict rule (KP Readers l.4133) DENIES 7/29 real dated events (24% false
negative → false silence, P-030) yet is 100% promised = saturated for career — too strict
and vacuous at once, the S187 ablation lesson. A softened non-gating "promise fact" was
rejected too (it would feed the user a verdict proven 24% wrong, contradicting the
ranking). Nothing lost: the primitives are already in the fact block and promise doctrine
is already in the corpus, applied by the interpreter (S161). Do not re-open without a NEW
mechanism that beats these numbers. Full rationale: SESSION_LOG S188. EXCLUDED per Sulabh
(S187): planner target-house-selection quality (an input issue, not classical doctrine).

---

**Original scope (retained as record):** Every doctrinal claim below is pinned to a
verified source (repo book file:line, or a labelled web tradition).

**Provenance:** S186 pilot finance-timing miss → S187 built an AA-rated N=10
Astro-Databank back-test (`scripts/probe_timing_backtest_adb.py`,
`scripts/probe_saturn_ablation.py`, `scripts/adb_charts.py`) + an opus
source-pinning pass. Tier 1 (remove the Saturn-return bonus `W_RET`) shipped in
commit `f5c771a` (dual-invalidated: measured net-harmful + unsourced). Tier 2 is
the remaining, larger half: the WHOLE transit sub-model is unsourced and
mis-shaped. See SESSION_LOG S187 and the S186/S187 Locked Decisions.

**Discipline (non-negotiable, from the S186 lock):** test-before-implement THEN
verify-from-source-books; NO hardcoding, NO manually-designed heuristics — only
fundamental vetted-source mechanisms; re-run both probes on the AA sample as the
gate; validate on MARRIAGE/CAREER/DEATH events only. Do not get swayed by a
number that merely "improves"; ground it in a renowned source first.

---

## 1. The problem (what is wrong with the current transit layer)

The live ranker (`agent/astro/timing_ranker.py`, post-S187) scores each
antardasha by summing hand-set weights. The SIGNIFICATOR part (`W_SIG` + the
S161 KP tier ladder + the S186 Shadbala capacity multiplier) is source-faithful.
The TRANSIT part is not. Four verified defects:

1. **Transit is additive and co-equal, but doctrine makes it SUBORDINATE.**
   Today `W_ACT`(1.0) + `W_JUP`(1.0) can equal or exceed two full significator
   hits — the confirmation layer out-voting the "what." Doctrine is unanimous
   that transit only *confirms* what the dasha/natal chart promises:
   - KP (repo `data/pdfs/krishnamurti-padhdhati-vol-3-english/docuri.com_6-kp-readers_djvu.txt` line 5532, verified): *"What is not indicated in the Natal Chart cannot be expected to materialize in full or to the desired extent, during the period of the transiting planets."*
   - BPHS-2 (repo `data/progress/BPHS - 2 RSanthanam.json` ~L4708, verified): Saturn-transit death-timing applies *"if the Dasa prevailing at that time be unfavourable"* — the transit delivers only what the dasha permits.

2. **Only Saturn + Jupiter transits are scored; doctrine weighs ALL planets, and
   names Sun/Moon/Rahu/Ketu as the primary timers.**
   - Phaladeepika (repo `data/progress/Phaladeepika ... .json` Adhyaya 26, p33/p322-323): per-planet transit houses + Vedha are given for all seven grahas, reckoned from the Moon.
   - KP (@47833): *"At the time of the event, Sun, Moon, and/or joint period rulers are generally found to be transiting in … the Star of the significator of that event."* The **Sun and Moon** are the primary fine-timers; **Rahu/Ketu** are explicitly grouped with Saturn as slow timers. We score none of them.

3. **The mechanism is wrong: we use sign-house + Saturn's 3/7/10 aspects; KP uses
   NAKSHATRA (star / sub) agreement with the acting significators.**
   KP judges "transit agrees" by whether a transiting planet sits in the STAR
   (nakshatra) area of a significator of the relevant houses (KP @47833/@52032).
   Our Saturn 3/7/10-aspect contact test touches 4 of 12 houses (a third of the
   chart), so `W_ACT` fires on a large fraction of windows — near-constant noise.

4. **The weights are invented.** No source numerically weights significator vs
   transit vs return; they RANK qualitatively and use binary agree/obstruct tests
   (the only numeric classical system, Ashtakavarga, scores bindus within one
   planet, not across terms). So `W_SIG/W_MD/W_ACT/W_JUP` have, at best, a source
   basis for their ORDERING, never their magnitudes.

**Measured corroboration (S187 ablation, N=10 AA):** no variant beats chance
except DEATH; removing the Saturn transit term *helped marriage* but *hurt death*
— i.e. a single flat Saturn weight is doing opposite things in different domains,
which a uniform hand-set number cannot be right about.

---

## 2. What to KEEP (do not break these)

- **The significator core** — `W_SIG` + KP tier ladder (`_sig_weight`, S161) +
  Shadbala capacity multiplier (`_strength_mult`, S186). This is the
  source-faithful "what/how-strongly" engine. KP's own significator term.
- **Saturn transit's value for DEATH.** The ablation showed Saturn transit
  genuinely helps death timing (maraka/time-lord role). Do NOT delete `W_ACT`;
  reshape it inside the subordinate framework.
- **The Ishta/Kashta quality tag** (S186) and the five-year lead selection (S158).
- **Byte-identical-default discipline:** every new signal must default OFF /
  neutral so an absent fact leaves scoring unchanged (as `_strength_mult` does).

---

## 3. Feasibility (already in the codebase — no new ephemeris)

- `agent/calculations/transits/gochara.py::TransitPlacement` already carries, per
  transiting planet: `planet_name, sign, longitude_sidereal, nakshatra (1-27),
  house_from_lagna, house_from_moon, is_retrograde`. `compute_gochara` computes
  ALL grahas incl. Sun/Moon/Mars/Rahu/Ketu.
- `agent/astro/transit_facts.py::_snapshot` currently exposes ONLY Saturn+Jupiter
  house-from-lagna (one call at the antardasha MIDPOINT). Extending it to expose
  every planet's `{house_from_lagna, house_from_moon, nakshatra}` is a dict change.
- `agent/calculations/kp/significator_engine.py` already computes `star_lord` per
  planet and the tier map; `sub_lords.py` computes sub-lords. So "transiting
  planet in the STAR of a significator of house H" is composable from existing data.

**Known approximation to decide on:** `_snapshot` samples the transit at the AD
MIDPOINT. For a multi-year AD the transit moves; KP times to the event instant.
Midpoint is a reasonable window-representative for RANKING, but see Open Decision D4.

---

## 4. The redesign — phased

### Phase A — expose the missing timers (cheap, low-risk, do first)
Extend `transit_facts._snapshot` to emit, for Sun, Moon, Mars, Rahu, Ketu (in
addition to Saturn/Jupiter): `house_from_lagna`, `house_from_moon`, `nakshatra`.
No ranker change yet. Add a fact-block-completeness test. This unblocks B and C
and is independently harmless (byte-identical scoring until the ranker reads it).

### Phase B — make transit SUBORDINATE to the significator (the structural fix)
The core change. Two candidate structures (pick one, source-justified):

- **B1 — GATE/MULTIPLIER (recommended).** Transit becomes a bounded multiplier on
  the significator score of a window the significators ALREADY promise; a window
  with zero significator support cannot be lifted by transit alone. This directly
  encodes "what is not indicated cannot materialize" (KP L5532). Shape mirrors the
  S186 capacity multiplier: centre 1.0, clamped band, default-neutral.
- **B2 — CAPPED ADDITIVE.** Keep additive terms but cap the TOTAL transit
  contribution strictly below one significator hit, so transit can reorder within
  a significator tier but never across it. Simpler diff; weaker doctrinal fit
  (still additive, still a magnitude guess).

Recommendation: **B1** — it is the structure doctrine actually describes (transit
*confirms/agrees*), and it removes a magnitude guess rather than adding one.

### Phase C — KP star/sub agreement (replace the aspect-geometry test)
Replace "Saturn contacts a target house via 3/7/10 aspect" with the KP test: a
transiting timer (Sun, Moon, Rahu, Ketu, Saturn, Jupiter, and the acting dasha
lords) *agrees* when it transits the STAR (nakshatra) of a significator of a
target house (KP @47833/@52032). Compose from Phase A's `nakshatra` +
`significator_engine.star_lord` + the existing significator table. Optionally
refine with the SUB-lord (not detrimental) per KP @57378. This is the largest
piece and can land after B.

### Phase D — Moon-reference-frame gochara (optional, evaluate)
Phaladeepika reckons gochara from the Moon (Janma Rasi), not the Lagna. `_snapshot`
already computes `house_from_moon`. Evaluate whether scoring from the Moon (or
both) improves the back-test; decide, do not assume.

---

## 5. Open design decisions (need Sulabh's ruling before building)

- **D1.** Phase B structure: GATE/multiplier (B1, recommended) vs capped-additive (B2)?
- **D2.** Which bodies count as timers? Proposed: Sun, Moon, Mars, Rahu, Ketu,
  Saturn, Jupiter + the acting MD/AD lords (per KP). Confirm the set.
- **D3.** Does the SUB-lord refinement (KP @57378, "sub lord not detrimental")
  enter Tier 2, or stay a later refinement?
- **D4.** Transit sampling: keep AD-midpoint (ranking-representative) or sample at
  finer granularity? (Finer = more ephemeris, more faithful to KP's event-instant.)
- **D5.** Moon vs Lagna reference frame for transit houses (Phase D) — test-decide.
- **D6.** Keep the invented `W_MD`/`W_JUP` magnitudes, or fold them into the same
  ordinal/gate structure so the whole model stops relying on guessed numbers?

---

## 6. Validation gate (same as Tier 1)

1. `scripts/probe_saturn_ablation.py` + `scripts/probe_timing_backtest_adb.py` on
   the AA N=10 sample — report strict-#1 and the N>3 discriminating subset vs
   chance, per kind. The bar: do NOT regress death; improve or hold marriage/career.
2. Ideally EXPAND the AA sample (more ADB charts) before trusting a Phase-C result.
3. Full offline suite green; Sulabh-chart sanity check (his job/flat/marriage).
4. Pin every mechanism in a source BEFORE coding it; no number without a basis.

## 7. Non-goals / risks
- **Non-goal:** adding more hand-tuned weights. Tier 2 should REDUCE reliance on
  invented magnitudes, not add them.
- **Risk:** Phase C (star/sub agreement) is a genuinely different mechanism; it
  could shift many rankings. Land B first (bounded, reversible), measure, then C.
- **Honest ceiling:** even a perfect transit layer will not make marriage/career
  "accurate" — the S187 data shows modest discrimination there regardless. Tier 2
  removes a distortion and aligns with doctrine; it is not a path to an oracle
  (there is no question→answer oracle for interpretation — fidelity, not truth).
