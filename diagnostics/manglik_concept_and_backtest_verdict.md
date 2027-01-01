# Manglik (Mangal Dosha) — concept verification + backtest verdict

**Date:** 2027-01-01. **Context:** A2 (compatibility cancellation) scoping. The
question: is our Mangal-dosha detection/cancellation sound, and can we validate
its real-world impact by sourcing birth data of people with a documented
divorce (Astro-Databank AA/A)? Answer: concept sound (keep the detector); the
outcome-based backtest is STRUCTURALLY DOOMED — validate by AstroSage parity,
not by divorce outcomes.

## Concept — verified against legitimate sources (do NOT re-litigate)
- **Detector is CORRECT as-is; do NOT change it.** Mars in houses
  {1,2,4,7,8,12} from **Lagna + Moon + Venus** (any one triggers) is the
  dominant *full* practitioner convention. Venus is the "contested third
  point"; Lagna-only is a common shortcut; **Lagna+Moon-only is NOT the
  standard** (that is a simpler variant some reports use). Dropping Venus =
  adopting a minority convention, not a fix. `mangal_dosha.py` already matches
  the standard strict method.
- **Cancellations C1/C2/C5/C7 + mutual(C6) are the well-sourced core.** Primary
  sources: Jataka Parijata, Muhurtha Chintamani, Jataka Chandrika, BPHS Ch.81.
  Most-consistently-cited = Jupiter aspect on Mars, Mars own/exalted sign,
  mutual Manglik — exactly our C5/C1/C2/C6. Longer lists (Mars-Rahu cancels,
  Mars-Venus-in-7th self-cancel, etc.) have NO primary citation → correctly
  excluded. C3 (debilitated) is weaker-sourced (Jataka Parijata) but defensible.
- **Severity:** our docstring says "no classical source / pop convention" — that
  is too strong. Trigger-count grading (1=mild, 2=moderate, 3=strong) is
  STANDARD PRACTITIONER CONSENSUS (practitioner, not classical-text). We already
  compute `dosha_triggers`; the COUNT is surfaceable as descriptive context —
  but never a scary "High" verdict, and never classical severity *weights*
  (those are not sourced).

## Base-rate / backtest verdict — divorce outcome-test is CLOSED
- Independent 100k-chart simulation (astromedha): ~50% Manglik from Lagna alone,
  ~75% from Lagna-or-Moon. Our 3-point method (incl. Venus) ~80%+.
- Measured on `public_figures.json` (107 AA/A timed charts): raw Manglik
  78–93% in EVERY group (divorced N=9 / married-no-divorce N=70 / neither N=27);
  effective (post-cancellation) ~22–29%, also FLAT across outcomes.
- => Two independent show-stoppers: (1) near-universal base rate = no
  discriminating variance; (2) N(divorced)=9 = no power. The apparent signal
  even points "wrong" (divorced 78% < married 84% = noise).
- **Do NOT run or re-propose an outcome-based (divorce/marriage-success)
  Manglik backtest.** A null would be uninformative (base-rate + sample
  artefact, not evidence about the rule). This is the WS#18 trap, confirmed in
  advance AND corroborated by an independent simulation.
- Honest critiques (legitimate sources) confirmed: BPHS does not use the term
  "Manglik" (later synthesis); once cancellations apply most people are exempt;
  non-Manglik also have difficult marriages => the label is LOW-SPECIFICITY.

## Action that FOLLOWS (A2 scope)
1. **Validate cancellation by AstroSage LABEL/SCORE PARITY** (does our
   cancellation fire where AstroSage reports "Low/No Mangal Dosha"), NOT by
   outcomes. Capture a few AstroSage cases incl. the recon's B3 ("Low" where we
   cancel outright).
2. **Presentation (the real value = no false alarm):** show raw dosha +
   whether cancellation fires + honest base-rate framing (common, low-
   specificity, not a marriage-blocker). Serves the no-fear-selling brand and is
   backed by the critical sources.
3. **Mutual-Manglik fix** (BPHS ch80 v48-49, in-repo): when both are Manglik,
   the per-person lines must reflect the cancellation (today `mutual` is
   computed but each line still says "present").
4. **Nadi/Bhakoot cancellation = CAVEAT only, NO score change** — the
   AstroSage-locked AC-2 test conflicts with MC p.180 on the score, and the
   same-nakshatra-different-pada rule is contested (can BLOCK marriage,
   "padavedha"). Surface the condition; never silently alter the 36-point total.

## Sources (practitioner consensus, not primary scripture — treat as leads)
- astromedha.in — "How Common Is Mangal Dosha, Really?" (base-rate simulation)
- jagannathhora.com — Mangal/Bhakoot/Nadi cancellation rule compilations (KP)
- onlinejyotish.com — kuja dosha nivarana; nadi/bhakoota kootam
- drikpanchang.com — Mangal Dosha calculator
- hindutone.com — "Mangal Dosha ... Balanced View"
- en.wikipedia.org — Mangala Dosha (BPHS-does-not-use-term note)
