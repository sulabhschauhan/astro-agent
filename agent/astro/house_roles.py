"""
agent/astro/house_roles.py
KP house-ROLE doctrine -> per-house weights for the timing ranker (S145).

WHY THIS EXISTS (S145, ratified in design chat):
  The planner emits a FLAT target-house list that mixes houses of different
  roles. For marriage it emits [2,7,8,11] (planner.py SYSTEM_PROMPT injects the
  8th as "mangalya"). The S144 ranker scored every target house identically, so
  a dasha lord signifying the 8th -- an obstacle house, NOT a KP marriage house
  -- earned the same marriage-timing credit as one signifying the 7th. That
  inflated runner-up windows (HANDOVER S145, Task 1).

  The clean fix is to weight each house by its ROLE in the domain: promotion
  houses score positively, obstacle/negation houses score zero (they neither
  reward nor -- yet -- penalise). This module holds that role->weight doctrine.

WHY IT IS NOT A PLANNER TABLE (the S124 lock):
  planner.py forbids a domain->house table: WHICH houses to examine is
  contextual LLM reasoning (bhavat-bhavam, widening), not a lookup. But the
  ROLE OF A HOUSE WITHIN A CHOSEN DOMAIN is FIXED CLASSICAL DOCTRINE -- 2/7/11
  always promote marriage, chart-independent -- exactly like the significator
  method hardcoded in calculations/kp/significator_engine.py. So role doctrine
  lives HERE, ranker-side, not in the planner. The planner is untouched; it
  still selects houses contextually. This module only *labels* the houses it
  already chose. The ranker itself stays domain-neutral (timing_ranker.py): it
  scores a weight map and never learns the word "marriage".

SCOPE (S145): MARRIAGE ONLY. Every other domain returns all-promotion weights,
  which makes the ranker byte-identical to its pre-S145 flat-set behaviour.
  Career/children targets are UNVALIDATED (only one ground-truth chart exists --
  Sulabh's marriage, 11 Dec 2019) and are deliberately left untouched until each
  has its own reference chart. Do NOT add a domain here without ground truth.

SOURCES (K-P-Reader-2, in data/pdfs/.../K-P-Reader-2_djvu.txt):
  - promotion {2,7,11}: "Houses 2, 7 and 11 are considered for marriage"
    (line ~12763; the significator method, lines ~13506-13518).
  - negation {1,6,10}: "12th house to any bhava is the negation of the Bhava"
    (line ~2871) applied to each promotion house -> 12th-from-2=1, 12th-from-7=6,
    12th-from-11=10.
  - obstacle {8}: mangalya / longevity-of-union (BPHS 8th = 2nd-from-7th). Absent
    from the KP marriage house-group, hence irrelevant to marriage ONSET timing.

Python 3.11.
"""
from __future__ import annotations

from typing import Iterable

# THRESHOLD DISCIPLINE (project rule: justification + scope guard + tuning note).
#   PROMOTION = 1.0  -- baseline. Equals the implicit weight every target house
#     carried in the S144 flat-set ranker, so a plan with only promotion houses
#     scores byte-identically to pre-S145.
#   OBSTACLE / NEGATION = 0.0  -- DROP semantics, NOT a penalty. A significator
#     hit on such a house contributes nothing to the marriage-timing score, which
#     removes the S144 inflation without introducing a tuning knob.
#   WHY ZERO AND NOT NEGATIVE: a negative weight is a tunable lever, and there is
#     exactly ONE marriage ground-truth chart. Tuning a lever on N=1 is forbidden
#     (SAMPLE-before-SCALE / THRESHOLD DISCIPLINE). Zero is the conservative,
#     defensible first step: it cannot change the #1 window (which scores on
#     promotion houses) and only strips spurious credit from runner-ups.
#   TUNING NOTE: negation houses (1,6,10 = loss/separation of the union) are
#     doctrinally a genuine NEGATIVE for marriage onset. Moving them below zero is
#     a real enhancement, but ONLY after >1 reference chart shows the current zero
#     under-penalising. The ranker's scoring is already weight-additive, so this
#     becomes a one-line change here plus a recorded justification -- no ranker or
#     interpreter edit. Do not make it on the marriage chart alone.
PROMOTION = 1.0
NEUTRALISED = 0.0  # obstacle + negation, "dropped" via zero weight

# domain -> {house: weight}. MARRIAGE ONLY (scope guard above).
#
# S189 HOUSE-PRIORITY (supersedes the flat S145 all-1.0 promotion weights):
# the three KP marriage houses are NOT co-equal -- the 7th is the PRINCIPAL house
# (KP-P3 l.740 "one of the houses is the principal house ... Marriage: 2,7,11 /
# Sub of 7th cusp"; Phaladeepika Adh.X Sl.13 times marriage off the 7th alone).
# The ORDER 7 > 2 > 11 is sourced + reasoned by MEANING, not assumed:
#   7th  = "legal bondage of husband and wife" (KP-P1 l.12571) = the union itself = PRIMARY
#   2nd  = "family set-up" (kutumba) = the spouse joining/expanding the family =
#          a DIRECT, marriage-SPECIFIC consequence = first support
#   11th = "permanent happiness / fulfilment of desire" = KP's GENERIC "desire met"
#          house (fires for career, wealth, anything) = marriage-relevant but NOT
#          marriage-specific = weakest support
# The STEP SIZE (0.25 between ranks) is NOT a cardinal source claim -- it is the SAME
# equal-step ordinal ladder already ratified for the significator tiers (S161). The
# ranker combines these house weights with the tier strength per connection under an
# l2 (root-sum-of-squares) aggregation, so (a) a genuinely strong connection to a
# lower house can cross a weak connection to the 7th, (b) a window touching only the
# 7th still beats one touching 2+11 (the subset order {7,2,11}>{7,2}>{7,11}>{7}>
# {2,11}>{2}>{11} holds at equal tiers), and (c) scattered weak breadth does not
# inflate. MEASURED on the AA back-test (S189): mean-norm 0.520->0.511, MRR
# 0.080->0.086 vs flat, zero false-silence, no regression. Full reasoning: SESSION_LOG
# S189 + docs/TIMING_VALIDATION_PLAYBOOK.md (the per-domain weight-selection method).
#
# GENERALISATION: every domain gets its own principal-ordinal from its own sourced
# meaning (KP-P3 l.740 gives the principal house per matter) -- NEVER a copied or
# assumed number. Add a domain here only after the same reasoned+vetted+measured pass.
_PRINCIPAL = 1.0      # the matter's principal house (marriage: 7th)
_SUPPORT_1 = 0.75     # first support, one ordinal step down (marriage: 2nd)
_SUPPORT_2 = 0.5      # second support, two steps down (marriage: 11th)
MARRIAGE_ROLES: dict[int, float] = {
    7: _PRINCIPAL,                                # principal -- the union
    2: _SUPPORT_1,                                # family set-up (marriage-specific)
    11: _SUPPORT_2,                               # fulfilment (generic, least specific)
    1: NEUTRALISED, 6: NEUTRALISED, 10: NEUTRALISED,  # negation (12th-from group)
    8: NEUTRALISED,                               # obstacle (mangalya, not KP-marriage)
}

DOMAIN_ROLES: dict[str, dict[int, float]] = {
    "marriage": MARRIAGE_ROLES,
}


# S188: natural KARAKA (timing significator) per domain -- the "third pillar" fed
# to the ranker exactly as the house-role weights are, so the ranker stays
# domain-neutral (timing_ranker owns the doctrine + the weight; this only names the
# planet). ONLY the matters MEASURED-POSITIVE on the AA 38-chart ADB scorecard carry
# one: marriage=Venus (Phaladeepika Adh.X Sl.14 -- marriage times in Venus's dasa)
# and longevity=Saturn (BPHS-1 ~#1228 -- ayu karaka; the planner's domain for death
# is "longevity"). Both raised disc@3 with ZERO regression elsewhere; children=Jupiter
# REGRESSED children and was REJECTED (don't re-add without a vetted timing source +
# a positive measurement). Every other domain has NO karaka -> the ranker's karaka
# term stays off -> byte-identical timing for every non-marriage/longevity question.
DOMAIN_KARAKA: dict[str, tuple[str, ...]] = {
    "marriage": ("Venus",),
    "longevity": ("Saturn",),
}


def karaka_for(domains: Iterable[str] | None) -> set[str] | None:
    """Union of the natural karaka planets for the planned domains that have one.
    None when no mapped domain is planned, so build_timing_ranking stays
    byte-identical for every question except marriage / longevity (S188)."""
    out: set[str] = set()
    for d in (domains or []):
        out.update(DOMAIN_KARAKA.get(d, ()))
    return out or None


# S188: the matter's relevant DIVISIONAL chart (shodashvarga) -- marriage is judged
# from the navamsa (D9). The ranker merges D9 occupant/owner significators into the
# EXISTING significator term (no new weight). ONLY marriage=D9 is live: it was
# MEASURED-positive on the AA scorecard (marriage strict#1 27->32%, above chance);
# children=D7 was tested and REJECTED (marginal: strict +3pp but top3 -3pp). Add a
# domain's varga here ONLY after it beats the scorecard with no regression. Every
# other domain -> no varga -> the ranker scores D1 only -> byte-identical.
DOMAIN_VARGA: dict[str, str] = {
    "marriage": "D9",
    # longevity/death -> D30 Trimsamsa (the classical arishta/misfortune chart).
    # MEASURED-positive on the AA scorecard (death mean-norm-IH 0.632->0.571, MRR
    # 0.511->0.544, paired 3 better/1 worse, no full-rank regression), ON TOP of the
    # Saturn ayu-karaka already live. CAVEAT: death N=14 is SMALL -- indicative, not
    # firm; RE-VALIDATE when death N grows (D3 Drekkana also helped but noisier/weaker-
    # sourced -> not wired). Saturn karaka is in DOMAIN_KARAKA["longevity"].
    "longevity": "D30",
}


def varga_for(domains: Iterable[str] | None) -> set[str] | None:
    """Set of varga codes for the planned domains that have one (marriage->D9).
    None when none is planned, so the ranker stays D1-only (byte-identical) for
    every question except marriage (S188)."""
    out = {DOMAIN_VARGA[d] for d in (domains or []) if d in DOMAIN_VARGA}
    return out or None


def weighted_targets(
    domains: Iterable[str] | None,
    houses: Iterable[int] | None,
) -> dict[int, float]:
    """Map the planner's flat target houses to role weights.

    Returns {house: weight}. The ranker consumes this dict directly.

    SCOPE GUARD: if NONE of the planned domains has a role map (i.e. anything
    other than marriage today), every house gets weight PROMOTION (1.0) and the
    ranker behaves exactly as the pre-S145 flat-set version -- no unvalidated
    domain is ever re-weighted.

    FAIL-SAFE: a house present in `houses` but not classified by any applicable
    role map keeps weight PROMOTION (1.0). We never silently zero a house the
    doctrine does not explicitly demote -- that would be narrowing.

    MULTI-DOMAIN: when several planned domains carry role maps, a house takes the
    MAX weight any of them assigns. Rationale: a house that is an obstacle for one
    domain but a promotion house for another (e.g. the 8th -- obstacle for
    marriage, promotion for longevity) must not be zeroed on account of the
    stricter domain. MAX is the widen-not-narrow choice and is forward-correct as
    more domains are added. (Moot today: marriage is the only mapped domain.)
    """
    house_list = [int(h) for h in (houses or [])]
    maps = [DOMAIN_ROLES[d] for d in (domains or []) if d in DOMAIN_ROLES]

    if not maps:  # SCOPE GUARD: unmapped domains -> pre-S145 behaviour
        return {h: PROMOTION for h in house_list}

    out: dict[int, float] = {}
    for h in house_list:
        weights = [m[h] for m in maps if h in m]
        out[h] = max(weights) if weights else PROMOTION  # FAIL-SAFE keep
    return out
