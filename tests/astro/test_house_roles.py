"""
tests/astro/test_house_roles.py
Unit tests for agent.astro.house_roles -- the KP house-ROLE -> weight doctrine
(S145). Pure (no ephemeris, no LLM).

Covers: marriage/longevity PRIORITY ordinals are sourced correctly and the maps
hold ONLY positive weights (S191 -- no zeros; obstacles are excluded by the
planner, not demoted here); the DIVORCE FIX (dissolution houses 6/12 are not
zeroed under marriage); the SCOPE GUARD (unmapped domains -> all-promotion, i.e.
pre-S145 behaviour); the FAIL-SAFE (unranked house kept at 1.0); and the
MULTI-DOMAIN max rule.
"""
from __future__ import annotations

from agent.astro import house_roles as hr


def test_marriage_house_priority_7_over_2_over_11():
    # S189 (supersedes the flat S145 all-1.0): the 7th is PRINCIPAL (the union),
    # 2nd is the first support (family set-up, marriage-specific), 11th the weakest
    # (generic fulfilment). Order 7 > 2 > 11 sourced+reasoned; step = the ratified
    # 0.25 tier-ladder convention. See house_roles.MARRIAGE_ROLES + SESSION_LOG S189.
    w = hr.weighted_targets(["marriage"], [2, 7, 11])
    assert w == {7: 1.0, 2: 0.75, 11: 0.5}
    assert w[7] > w[2] > w[11]


def test_marriage_roles_are_positive_ordinals_only():
    # S191 STRUCTURAL INVARIANT: the role maps hold ONLY positive priority
    # ordinals -- NO zero entries. Obstacles are excluded by the planner (they go
    # in plan.obstacle_houses, never reach the ranker), not zeroed here. This is
    # the change that lets one map serve every intent (6 is a divorce promoter).
    assert set(hr.MARRIAGE_ROLES) == {7, 2, 11}
    assert all(v > 0 for v in hr.MARRIAGE_ROLES.values())
    assert all(v > 0 for v in hr.LONGEVITY_ROLES.values())
    assert not hasattr(hr, "NEUTRALISED")  # the zero constant is gone


def test_marriage_obstacle_eighth_not_in_houses_contributes_nothing():
    # S191 (supersedes the S145 zero): the 8th is an OBSTACLE -> the planner keeps
    # it in obstacle_houses, so the ranker's marriage houses are [2,7,11] and the
    # 8th simply is not a term. Byte-identical OUTCOME to the old zero (0 either
    # way), via EXCLUSION not a zero-weight.
    w = hr.weighted_targets(["marriage"], [2, 7, 11])
    assert w == {7: 1.0, 2: 0.75, 11: 0.5}
    assert 8 not in w
    # And if an 8 ever leaks into houses, it is NOT zeroed any more -> flat 1.0
    # (the residual risk the planner's split guards; documented, not hidden).
    w2 = hr.weighted_targets(["marriage"], [2, 7, 8, 11])
    assert w2[8] == 1.0


def test_dissolution_houses_6_12_not_zeroed_under_marriage():
    # THE DIVORCE FIX (S191): a dissolution question is domain=marriage with
    # promoters [6,7,12]. The 6th (12th-from-7th = separation) must NOT be zeroed
    # -- under the old MARRIAGE_ROLES it dropped to 0.0, silencing the primary
    # separation house. Now 6 and 12 are absent from the map -> flat promotion.
    w = hr.weighted_targets(["marriage"], [6, 7, 12])
    assert w == {6: 1.0, 7: 1.0, 12: 1.0}
    assert w[6] == 1.0  # the house that used to be wrongly zeroed


def test_longevity_house_priority_2_over_7_over_8():
    # S190: death's maraka houses are NOT co-equal. 2nd = PRINCIPAL killer (BPHS-1
    # p440: "the 2nd is given a more important place to kill than the 7th"; double-
    # qualified -- 12th-from-3rd AND 7th-from-8th); 7th = maraka support; 8th =
    # randhra/ayus longevity CONTAINER (BPHS-1 p439), least specific to the death
    # event. Order 2 > 7 > 8 sourced+reasoned; 0.25 step = ratified convention.
    # MEASURED on the AA back-test (death N=58 under l2): helps, 0 false-silence.
    w = hr.weighted_targets(["longevity"], [2, 7, 8])
    assert w == {2: 1.0, 7: 0.75, 8: 0.5}
    assert w[2] > w[7] > w[8]


def test_longevity_weights_never_exceed_flat():
    # SAFETY INVARIANT: every longevity weight <= the pre-S190 flat 1.0, so for ANY
    # houses the contextual planner emits the priority map can only DE-emphasize non-
    # principal houses vs flat -- never inflate one above flat. An extra (unmapped)
    # house keeps the fail-safe 1.0 (widen-not-narrow).
    w = hr.weighted_targets(["longevity"], [2, 7, 8, 12, 6])
    assert all(v <= 1.0 for v in w.values())
    assert w[12] == 1.0 and w[6] == 1.0   # unmapped -> fail-safe keep


def test_scope_guard_unmapped_domain_is_all_promotion():
    # career/children are NOT mapped -> every house weight 1.0, so the ranker is
    # byte-identical to pre-S145. This is the scope guard that protects the
    # unvalidated domains.
    for dom in ("career", "children", "wealth", "timing_dasha"):
        w = hr.weighted_targets([dom], [2, 6, 8, 10, 11])
        assert set(w.values()) == {1.0}, dom


def test_scope_guard_empty_and_none_domains():
    assert hr.weighted_targets([], [2, 7, 8, 11]) == {2: 1.0, 7: 1.0, 8: 1.0, 11: 1.0}
    assert hr.weighted_targets(None, [7, 8]) == {7: 1.0, 8: 1.0}


def test_failsafe_unclassified_house_kept():
    # House 5 (e.g. love-marriage) is not in the marriage role map -> must stay 1.0,
    # never silently demoted (that would be narrowing). S191: nothing is zeroed any
    # more, so an unranked house -- including a stray 8 -- is kept at flat promotion.
    w = hr.weighted_targets(["marriage"], [5, 7, 8])
    assert w[5] == 1.0 and w[7] == 1.0 and w[8] == 1.0


def test_multidomain_max_rule_takes_higher_priority():
    # When two mapped domains share a house, it takes the MAX (strongest promotion)
    # any of them assigns -- widen-not-narrow. S191: all weights are positive, so MAX
    # just picks the higher priority (it can never resurrect a zero, there are none).
    hr.DOMAIN_ROLES["_test_dom"] = {7: 0.5, 2: 1.0}
    try:
        w = hr.weighted_targets(["marriage", "_test_dom"], [7, 2])
        assert w[7] == 1.0   # max(marriage 1.0, _test_dom 0.5)
        assert w[2] == 1.0   # max(marriage 0.75, _test_dom 1.0)
    finally:
        del hr.DOMAIN_ROLES["_test_dom"]


def test_empty_houses_returns_empty():
    assert hr.weighted_targets(["marriage"], []) == {}
    assert hr.weighted_targets(["marriage"], None) == {}


# --- S188: domain -> natural karaka (timing significator) ----------------------
def test_karaka_for_maps_only_measured_positive_domains():
    # marriage=Venus (Phaladeepika Adh.X Sl.14), longevity=Saturn (BPHS ayu karaka);
    # both measured-positive on the AA scorecard. children/Jupiter was REJECTED.
    assert hr.karaka_for(["marriage"]) == {"Venus"}
    assert hr.karaka_for(["longevity"]) == {"Saturn"}
    assert hr.karaka_for(["marriage", "longevity"]) == {"Venus", "Saturn"}


def test_karaka_for_is_none_for_unmapped_domains():
    # Every other domain -> None, so the ranker's karaka term stays off ->
    # byte-identical timing for all non-marriage/longevity questions (no regression).
    for d in ("career", "children", "wealth", "health", "education", "property"):
        assert hr.karaka_for([d]) is None
    assert hr.karaka_for([]) is None
    assert hr.karaka_for(None) is None
    # a mixed plan still yields only the mapped domain's karaka
    assert hr.karaka_for(["career", "marriage"]) == {"Venus"}


def test_varga_for_marriage_d9_and_career_d10():
    # marriage -> D9 (S188) and career -> D10 (S192), both measured-positive; every
    # other domain -> None (byte-identical).
    assert hr.varga_for(["marriage"]) == {"D9"}
    assert hr.varga_for(["career"]) == {"D10"}            # S192: Dasamsa, measured
    assert "career" not in hr.DOMAIN_ROLES                 # S192: no house-priority (flat)
    assert "career" not in hr.DOMAIN_KARAKA                # S192: no karaka (Sun/Saturn rejected)
    # S190: D30 REMOVED from longevity. It was wired S188 on N=14 under the old SUM
    # aggregation; re-validated under the S189 l2 aggregation on the grown AA sample
    # (death N=58) it no longer helps (+Saturn->+Saturn+D30 paired 16 better/28 worse,
    # identical mean-norm). So longevity -> no varga (D1-only), byte-identical to
    # pre-S188. (SESSION_LOG S190; docs/TIMING_VALIDATION_PLAYBOOK.md.)
    assert hr.varga_for(["longevity"]) is None
    assert hr.varga_for(["children"]) is None   # D7 was tested + rejected (marginal)
    assert hr.varga_for([]) is None and hr.varga_for(None) is None
    assert hr.varga_for(["wealth", "marriage"]) == {"D9"}
