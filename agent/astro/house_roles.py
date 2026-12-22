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

SCOPE: MARRIAGE (S145/S189) + LONGEVITY (S190). Every other domain returns
  all-promotion weights, making the ranker byte-identical to its pre-S145 flat-set
  behaviour. A domain earns a role map ONLY after the reasoned+vetted+MEASURED pass
  on the AA back-test (docs/TIMING_VALIDATION_PLAYBOOK.md): career/children/education
  are UNVALIDATED here and deliberately left flat until each clears that bar. Do NOT
  add a domain without the measurement + a source for the house ORDER.

POLARITY LIVES WITH THE PLANNER, MAGNITUDE LIVES HERE (S191). A house's POLARITY
  -- does it PROMOTE the asked outcome or OBSTRUCT it -- is INTENT-DEPENDENT and
  cannot be a static per-domain fact: the 6th OBSTRUCTS marriage-formation but IS
  the primary target of SEPARATION; the 8th obstructs marriage-onset but PROMOTES
  death. Only the planner knows the intent, so IT decides polarity: `plan.houses`
  carries the PROMOTERS (the houses whose activation times the outcome) and
  `plan.obstacle_houses` the examined-but-against houses. The ranker consumes ONLY
  `plan.houses`, so an obstacle contributes exactly 0 by EXCLUSION -- no zero-weight
  entry is ever needed here. These maps therefore hold ONLY positive priority
  ordinals among promoters; they NEVER zero a house (that was the S145-S190 patchwork
  -- a static per-domain negation table that broke the moment an intent reused a
  house, e.g. 6 for divorce). SUPERSEDES the S145 negation/obstacle zeros.

SOURCES (K-P-Reader-2, in data/pdfs/.../K-P-Reader-2_djvu.txt):
  - promotion {2,7,11}: "Houses 2, 7 and 11 are considered for marriage"
    (line ~12763; the significator method, lines ~13506-13518). Priority 7>2>11 (S189).
  - The old {1,6,10} negation / {8} obstacle entries are DELETED: those are the
    planner's `obstacle_houses` for a formation question, not promoters, so they
    never reach the ranker. For a DISSOLUTION question the planner emits 6,12 as
    PROMOTERS (12th-/6th-from-7th; bhavat-bhavam) -- which this map now leaves at
    flat promotion (fail-safe) rather than wrongly zeroing.

Python 3.11.
"""
from __future__ import annotations

from typing import Iterable

# THRESHOLD DISCIPLINE (project rule: justification + scope guard + tuning note).
#   PROMOTION = 1.0  -- baseline. Equals the implicit weight every target house
#     carried in the S144 flat-set ranker, so a plan whose promoters are all at
#     the principal weight scores byte-identically to the flat set.
#   NO ZERO WEIGHTS (S191). These maps hold ONLY positive priority ordinals among
#     promoter houses. An obstacle/negation house is NOT demoted here -- it is kept
#     out of `plan.houses` by the planner (it lives in `plan.obstacle_houses`), so
#     the ranker never sees it and it contributes exactly 0 by EXCLUSION. This
#     replaces the S145-S190 static zero entries, which could not express an
#     intent that reuses a house (6 obstructs marriage but IS the divorce target).
#   PRIORITY STEP = 0.25, the ratified ordinal ladder (S161/S189), NOT a fitted
#     lever. A house a map does not list keeps the fail-safe PROMOTION (1.0):
#     widen-not-narrow -- never silently demote a house the doctrine did not rank.
PROMOTION = 1.0

# domain -> {house: weight}. MARRIAGE + LONGEVITY (scope guard above).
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
    # S191: the old 1/6/10 negation + 8 obstacle ZERO entries are DELETED. Those are
    # the planner's obstacle_houses for a FORMATION question (never promoters), so
    # they never reach the ranker -- excluded, not zeroed. And for a DISSOLUTION
    # question the planner emits 6,12 as PROMOTERS, which must NOT be zeroed here.
}

# S190 DEATH HOUSE-PRIORITY (longevity domain) -- the same reasoned+vetted+measured
# pass applied to death's maraka houses [2,7,8]. The three are NOT co-equal:
#   2nd  = maraka + DOUBLE-qualified (12th-from-3rd AND 7th-from-8th) -> BPHS-1 p440:
#          "the 2nd is given a MORE IMPORTANT place to kill than the 7th" = PRINCIPAL.
#   7th  = maraka (single qualification) = first support.
#   8th  = randhra/ayus, the LONGEVITY house itself (BPHS-1 p439: "the 3rd and 8th are
#          the two houses of longevity") = the lifespan/manner CONTAINER, not the
#          death-INFLICTOR = least specific for timing the death EVENT = second support.
# ORDER 7<2 and 8 least is sourced (BPHS-1 p440/p439) + reasoned from house MEANING; the
# 0.25 STEP is the ratified ordinal-ladder CONVENTION (S161), not fitted. Combined with
# tier under l2 (S189). SAFETY: every weight is <= the pre-S190 flat 1.0, so for ANY
# houses the (contextual) planner emits the priority map can only DE-emphasize non-
# principal houses relative to flat -- it never inflates one above flat, so worst case
# (planner adds houses beyond 2,7,8) it degrades toward the old flat behaviour (no harm),
# best case (emits exactly 2,7,8) full benefit. MEASURED on the AA back-test (S190, death
# N=58 under l2): plausible-set mean-norm 0.524->0.507 (base) / 0.488->0.477 (live
# +Saturn), paired 26-27 better vs 11-12 worse (~2.3:1), ZERO false-silence -- a small,
# directional, regression-free fidelity gain (the S189 marriage-priority profile).
# Full reasoning: SESSION_LOG S190; docs/TIMING_VALIDATION_PLAYBOOK.md.
LONGEVITY_ROLES: dict[int, float] = {
    2: _PRINCIPAL,    # principal maraka -- double-qualified (12th-from-3rd, 7th-from-8th)
    7: _SUPPORT_1,    # maraka (single qualification)
    8: _SUPPORT_2,    # randhra / ayus -- longevity container, not the inflictor
}

DOMAIN_ROLES: dict[str, dict[int, float]] = {
    "marriage": MARRIAGE_ROLES,
    "longevity": LONGEVITY_ROLES,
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
    # S192: career -> D10 Dasamsa (the universally-vetted career divisional, the D9-for-
    # marriage analog). MEASURED on the clean ASCENSION subset (N=18 -- inaugurations /
    # took-office / appointments; the confounded lagging-award, debut and resignation
    # "career" events are EXCLUDED, the S188 confound quantified): +D10 flat improves
    # plausible-set mean-norm 0.448->0.399, paired 7 better/6 worse (delta -0.049), MRR
    # ~flat, ZERO false-silence. House-priority was TESTED + REJECTED for career (both
    # sourced orders {10>11>6>2} and {10>6>11>2} scored WORSE than flat -- the four KP
    # career houses 2,6,10,11 genuinely co-fire for a rise-to-office, so flat is right;
    # hence NO CAREER_ROLES map). Career KARAKA also REJECTED (Sun paired 2/14 harmful;
    # Saturn aggregate-better but paired 6/10 net-negative -- fails the clean-signal bar).
    # So D10 is the ONLY career lever. Harness: diagnostics/adb/career_house_priority_ab.py.
    "career": "D10",
    # longevity/death -> NO varga. D30 Trimsamsa was wired S188 on an N=14 scorecard
    # under the OLD additive-SUM aggregation (death mean-norm-IH 0.632->0.571). S190
    # RE-VALIDATED it under the S189 l2 aggregation on the grown AA sample (death N=58):
    # D30 NO LONGER HELPS -- isolated +Saturn -> +Saturn+D30 is paired 16 better / 28
    # worse on the honest plausible set with identical mean-norm (0.488->0.488), and
    # in-horizon MRR 0.534->0.525 (paired 4/7). Its S188 win did not survive sum->l2 +
    # 4x more data, so D30 is REMOVED (reverts to D1-only varga for longevity). The
    # Saturn ayu-karaka stays live in DOMAIN_KARAKA["longevity"] (it clearly helps:
    # plausible mean-norm 0.524->0.488). Do NOT re-add a death varga without a fresh
    # measurement that clears the bar under l2. (22nd-drekkana lord also tested S190 and
    # REJECTED: paired 12/32 -- its classical use is interpretive selection-of-weakest,
    # not an additive timer; it stays in the corpus/interpreter per S161.)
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
    """Map the planner's PROMOTER target houses to priority weights.

    `houses` is `plan.houses` -- the PROMOTERS only (the planner keeps obstacle
    houses in `plan.obstacle_houses`, which never reaches here; S191). Returns
    {house: weight}; the ranker consumes this dict directly and only ever sees
    promoters, so an obstacle contributes 0 by EXCLUSION, never a zero weight.

    SCOPE GUARD: if NONE of the planned domains has a role map (i.e. anything
    other than marriage/longevity today), every house gets weight PROMOTION (1.0)
    and the ranker behaves exactly as the pre-S145 flat-set version -- no
    unvalidated domain is ever re-weighted.

    FAIL-SAFE: a house present in `houses` but not ranked by any applicable role
    map keeps weight PROMOTION (1.0). We never silently demote a house the doctrine
    did not rank -- that would be narrowing. (This is why a dissolution question's
    6/12, absent from the marriage map, correctly stay at flat promotion rather
    than being zeroed.)

    MULTI-DOMAIN: when several planned domains carry role maps, a house takes the
    MAX weight any of them assigns -- the widen-not-narrow choice (the strongest
    promotion any planned matter gives the house), forward-correct as domains grow.
    (All map weights are now positive, so MAX never resurrects a zero; it simply
    picks the higher priority.)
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
