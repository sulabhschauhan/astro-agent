"""Tests for agent/astro/capability_gate.py -- the Stage 1.5 honest-refusal gate.

HARDEST CASE FIRST: the tests that matter are the mixed-domain ones, where a
question is partly answerable and partly not. Pure "when will I marry" is easy;
"what does my chart say about marriage and when will it happen" is the case
that decides whether the product is honest or fabricates.
"""
from __future__ import annotations

import pytest

from agent.astro import capability_gate as CG
from agent.astro.planner import Plan


def _plan(domains, time_scope="none", in_scope=True):
    return Plan(
        question="q", domains=list(domains), houses=[1],
        whose_chart="self", time_scope=time_scope,
        in_scope=in_scope, reasoning="r",
    )


# ── the declaration must match reality ─────────────────────────────────────

def test_fact_block_provides_matches_what_pipeline_actually_renders():
    """FACT_BLOCK_PROVIDES is a promise about pipeline._fact_block. If the two
    drift, the gate stops protecting anything -- so pin them together."""
    from agent.astro import pipeline
    facts = {"lord_house_map": {h: 1 for h in range(1, 13)},
             "ascendant_sign": "Leo"}
    block = pipeline._fact_block(facts)

    assert "Ascendant sign:" in block, "ascendant_sign capability claimed but not rendered"
    assert block.count("its lord sits in house") == 12, \
        "lord_house_map capability claimed but 12 placements not rendered"
    # planet_positions: claimed since S129, so the block must render them when
    # the facts carry them -- and must NOT invent a line when they are absent.
    assert "is in house" not in block, "no planet facts supplied, yet planets rendered"
    with_planets = pipeline._fact_block(dict(facts, planet_positions={
        "Sun": {"house": 4, "sign": "Pisces"}, "Ketu": {"house": 9, "sign": "Leo"}}))
    assert "Sun is in house 4 (Pisces)." in with_planets
    assert "Ketu is in house 9 (Leo)." in with_planets
    # These facts carry no dasha_periods, so the guarded dasha section must not
    # render (S141): the block mentions dasha ONLY when the facts carry it, exactly
    # like yogas/navamsa. A dasha render for a dasha-less dict would break the
    # legacy-dict byte-identity pin below.
    assert "dasha" not in block.lower(), (
        "dasha rendered for a facts dict that carries no dasha_periods -- the "
        "dasha section must be guarded on presence")
    assert CG.FACT_BLOCK_PROVIDES == frozenset(
        {"ascendant_sign", "lord_house_map", "planet_positions", "house_lords",
         "aspects", "dignity", "navamsa", "yogas", "dasha_periods", "transits", "current_transits", "shadbala", "bhava_bala", "special_lagnas", "ashtakavarga", "jaimini", "divisional",
         "muhurta", "lucky_unlucky",
         "ingress", "combustion", "masa", "friendship", "yogini", "narayana",
         "ashtottari", "varshaphal", "life_context", "maraka",
         "kp_seventh_cusp_sub_lord", "kp_cusp_sub_lords", "kp_planet_significations", "lal_kitab",
         "native_gender"})


def test_dasha_capability_is_rendered_when_the_facts_carry_it():
    """The S141 dasha fact class: rendered when chart_facts carries it, absent
    otherwise, and declared in FACT_BLOCK_PROVIDES (the growth-contract pin).
    Pratyantar is NOT a key here -- it is suppressed in chart_facts._read_dasha,
    so the block can never surface it."""
    from agent.astro import pipeline
    facts = {"lord_house_map": {h: 1 for h in range(1, 13)},
             "ascendant_sign": "Leo"}
    assert "Vimshottari dasha timeline" not in pipeline._fact_block(facts)
    with_dasha = pipeline._fact_block(dict(facts, dasha_periods={
        "mahadasha": {"lord": "Ketu", "start": "1 Aug 2025", "end": "1 Aug 2032"},
        "antardasha": {"lord": "Venus", "start": "29 Dec 2025", "end": "28 Feb 2027"},
        "mahadasha_tree": [
            {"mahadasha": {"lord": "Mercury", "start": "1 Aug 2008", "end": "1 Aug 2025"},
             "antardashas": [{"lord": "Sun", "start": "28 Oct 2014", "end": "4 Sep 2015"}],
             "phase": "past"},
            {"mahadasha": {"lord": "Ketu", "start": "1 Aug 2025", "end": "1 Aug 2032"},
             "antardashas": [{"lord": "Venus", "start": "29 Dec 2025", "end": "28 Feb 2027"}],
             "phase": "current"}],
        "drift_note": "approximate; +/-37 days"}))
    # the COMPLETE tree (gap #2): past MD + its sub-periods, the current MD tagged,
    # and the running sub-period marked -- every date the model needs, so it never
    # computes one.
    assert "Mercury major period (1 Aug 2008 to 1 Aug 2025) [past]" in with_dasha
    assert "Sun sub-period (28 Oct 2014 to 4 Sep 2015)" in with_dasha   # the once-fabricated AD
    assert "Ketu major period (1 Aug 2025 to 1 Aug 2032) [CURRENT]" in with_dasha
    assert "Venus sub-period (29 Dec 2025 to 28 Feb 2027)   <- the sub-period running now" in with_dasha
    assert "do not compute or estimate any period yourself" in with_dasha
    assert "+/-37 days" in with_dasha                                  # drift hedge stated
    assert "dasha_periods" in CG.FACT_BLOCK_PROVIDES


def test_lucky_unlucky_capability_is_rendered_when_the_facts_carry_it():
    """The S147 lucky/unlucky fact class: rendered when chart_facts carries it,
    absent otherwise, and declared in FACT_BLOCK_PROVIDES (the growth-contract
    pin). The verdict carries its ruling planet + houses so the interpreter can
    GROUND the day, not assert it."""
    from agent.astro import pipeline
    facts = {"lord_house_map": {h: 1 for h in range(1, 13)},
             "ascendant_sign": "Leo"}
    assert "Lucky / unlucky weekdays" not in pipeline._fact_block(facts)
    with_lucky = pipeline._fact_block(dict(facts, lucky_unlucky={
        "weekdays": {
            "Thursday": {"lord": "Jupiter", "houses_ruled": [1, 4], "verdict": "favourable"},
            "Friday": {"lord": "Venus", "houses_ruled": [6, 11], "verdict": "avoid"}},
        "favourable_days": ["Thursday"], "avoid_days": ["Friday"]}))
    assert "Lucky / unlucky weekdays" in with_lucky
    assert "Thursday (ruled by Jupiter, lord of house(s) 1, 4)" in with_lucky
    assert "Friday (ruled by Venus, lord of house(s) 6, 11)" in with_lucky
    assert "lucky_unlucky" in CG.FACT_BLOCK_PROVIDES


def test_lal_kitab_capability_is_rendered_when_the_facts_carry_it():
    """The S170 Lal Kitab debt fact class: rendered (LABELLED) when chart_facts
    carries a debt, absent otherwise, and declared in FACT_BLOCK_PROVIDES."""
    from agent.astro import pipeline
    facts = {"lord_house_map": {h: 1 for h in range(1, 13)},
             "ascendant_sign": "Leo"}
    assert "LAL KITAB" not in pipeline._fact_block(facts)
    with_lk = pipeline._fact_block(dict(facts, lal_kitab={
        "debts": [{"debt": "Debt to Mother", "debt_planet": "Moon",
                   "trigger_house": 4, "enemy_planets": ["Ketu"],
                   "source_page": 133, "ocr_check": False}],
        "father_debt_indicator": False, "errors": []}))
    assert "LAL KITAB -- SECOND OPINION" in with_lk
    assert "Debt to Mother -- from Moon in house 4 with Ketu" in with_lk
    assert "lal_kitab" in CG.FACT_BLOCK_PROVIDES


def test_lal_kitab_renders_house_dignity_and_father_verdict():
    """Stage 1: the labelled second opinion surfaces house-based dignity (the
    Parashari clash) and the father-debt VERDICT, not the old indicator."""
    from agent.astro import pipeline
    facts = {"lord_house_map": {h: 1 for h in range(1, 13)}, "ascendant_sign": "Leo"}
    out = pipeline._fact_block(dict(facts, lal_kitab={
        "debts": [], "dignities": {"Saturn": "debilitated", "Rahu": "exalted"},
        "states": {"pious": {"pious": False}, "blind": {"blind": False}},
        "father_debt": {"verdict": "indicated_not_confirmed"}, "errors": []}))
    assert "debilitated-by-house: Saturn" in out
    assert "exalted-by-house: Rahu" in out
    assert "NOT confirmed" in out and "NO" in out  # father-debt verdict, not a claim


def test_lal_kitab_renders_confirmed_father_pious_and_blind():
    from agent.astro import pipeline
    facts = {"lord_house_map": {h: 1 for h in range(1, 13)}, "ascendant_sign": "Leo"}
    out = pipeline._fact_block(dict(facts, lal_kitab={
        "debts": [], "dignities": {"Mars": "exalted"},
        "states": {"pious": {"pious": True}, "blind": {"blind": True}},
        "father_debt": {"verdict": "confirmed"}, "errors": []}))
    assert "CONFIRMED" in out
    assert "Pious chart" in out
    assert "Blind-planet chart" in out


def test_lal_kitab_partial_check_suppresses_dignity_and_father_lines():
    from agent.astro import pipeline
    facts = {"lord_house_map": {h: 1 for h in range(1, 13)}, "ascendant_sign": "Leo"}
    out = pipeline._fact_block(dict(facts, lal_kitab={
        "debts": [], "dignities": {"Saturn": "debilitated"},
        "states": {"pious": {"pious": False}, "blind": {"blind": False}},
        "father_debt": {"verdict": "indicated_not_confirmed"},
        "errors": ["Jupiter: no house placement provided"]}))
    assert "INCOMPLETE" in out
    assert "debilitated-by-house" not in out  # suppressed on a partial check
    assert "father debt" not in out


def test_lal_kitab_renders_explicit_none_when_checked_but_no_debt_found():
    """Fabrication guard (S170): placements checked, no debt fired -> the block
    must still render an explicit 'detected: NONE' so the debt-meaning corpus in
    the payload cannot make the interpreter invent one (the S153 empty-tier fix)."""
    from agent.astro import pipeline
    facts = {"lord_house_map": {h: 1 for h in range(1, 13)}, "ascendant_sign": "Leo"}
    with_none = pipeline._fact_block(dict(facts, lal_kitab={
        "debts": [], "father_debt_indicator": False, "errors": []}))
    assert "LAL KITAB -- SECOND OPINION" in with_none
    assert "Detected on this chart: NONE" in with_none
    assert "Debt to" not in with_none


def test_lal_kitab_incomplete_check_does_not_read_as_no_debt():
    """An incomplete check (missing placements -> detect_debts.errors) must NOT
    render an authoritative 'NONE'; it says the check could not run fully."""
    from agent.astro import pipeline
    facts = {"lord_house_map": {h: 1 for h in range(1, 13)}, "ascendant_sign": "Leo"}
    partial = pipeline._fact_block(dict(facts, lal_kitab={
        "debts": [], "father_debt_indicator": False,
        "errors": ["Jupiter: no house placement provided"]}))
    assert "INCOMPLETE" in partial
    assert "Detected on this chart: NONE" not in partial


def test_lal_kitab_partial_with_a_debt_still_flags_incomplete():
    """Finding A (this session): a firing debt must NOT hide the partial-check
    banner. Debt present AND placements missing -> list the debt, flag the check
    INCOMPLETE, and still suppress the Stage-1 findings. Before the consolidation
    the INCOMPLETE note was an elif of the no-debt branch, so a debt silenced it."""
    from agent.astro import pipeline
    facts = {"lord_house_map": {h: 1 for h in range(1, 13)}, "ascendant_sign": "Leo"}
    out = pipeline._fact_block(dict(facts, lal_kitab={
        "debts": [{"debt": "Debt to Mother", "debt_planet": "Moon",
                   "trigger_house": 4, "enemy_planets": ["Ketu"],
                   "source_page": 133}],
        "dignities": {"Saturn": "debilitated"},
        "states": {"pious": {"pious": False}, "blind": {"blind": False}},
        "father_debt": {"verdict": "indicated_not_confirmed"},
        "errors": ["Jupiter: no house placement provided"]}))
    assert "Debt to Mother -- from Moon in house 4 with Ketu" in out  # debt listed
    assert "INCOMPLETE" in out                 # ... AND still flagged partial
    assert "debilitated-by-house" not in out   # Stage-1 dignity suppressed
    assert "Pitra Rin" not in out              # ... and the father verdict too


def test_lal_kitab_renders_explicit_none_father_debt():
    """Finding B (this session): a 'none' father-debt verdict must render an
    explicit NONE line (fabrication guard), not stay silent as it did before."""
    from agent.astro import pipeline
    facts = {"lord_house_map": {h: 1 for h in range(1, 13)}, "ascendant_sign": "Leo"}
    out = pipeline._fact_block(dict(facts, lal_kitab={
        "debts": [], "dignities": {},
        "states": {"pious": {"pious": False}, "blind": {"blind": False}},
        "father_debt": {"verdict": "none"}, "errors": []}))
    assert "Debt-to-Father (Pitra Rin): NONE" in out
    assert "Do NOT assert a father debt" in out


def test_lal_kitab_renders_state_negatives_on_a_complete_clean_chart():
    """'Capture what is firing and what is not': on a complete chart the pious
    negative is authoritative ('no'), but the blind negative is NOT (enmity
    branch deferred) and is reported as such, never a bare 'not blind'. Also
    the dignity line renders with 'none' fallbacks rather than vanishing."""
    from agent.astro import pipeline
    facts = {"lord_house_map": {h: 1 for h in range(1, 13)}, "ascendant_sign": "Leo"}
    out = pipeline._fact_block(dict(facts, lal_kitab={
        "debts": [], "dignities": {},
        "states": {"pious": {"pious": False}, "blind": {"blind": False}},
        "father_debt": {"verdict": "none"}, "errors": []}))
    assert "Pious chart (def 29): no." in out
    assert "not by the implemented test" in out      # blind negative is qualified
    assert "exalted-by-house: none" in out            # dignity renders, not hidden


def test_yogas_capability_is_rendered_when_the_facts_carry_it():
    """The S133 yoga fact class: rendered when chart_facts carries it, absent
    otherwise, and declared in FACT_BLOCK_PROVIDES (the growth-contract pin)."""
    from agent.astro import pipeline
    facts = {"lord_house_map": {h: 1 for h in range(1, 13)},
             "ascendant_sign": "Leo"}
    assert "Yogas PRESENT" not in pipeline._fact_block(facts)
    with_yogas = pipeline._fact_block(dict(facts, yogas={
        "fired": [{"id": "harsha_yoga", "name": "Harsha Yoga",
                   "reason": "the 6th lord is in the 6th"}],
        "ruled_out": [{"id": "gajakesari_yoga", "name": "Gajakesari Yoga",
                       "reason": "not in a mutual kendra"}]}))
    assert "Yogas PRESENT in the chart" in with_yogas
    assert "Harsha Yoga" in with_yogas
    assert "Yogas CHECKED and NOT present" in with_yogas
    assert "yogas" in CG.FACT_BLOCK_PROVIDES


def test_navamsa_is_restated_and_rendered_when_the_caller_supplies_it():
    """D9 has been oracle-clean since S20 and unwired ever since. The adapter
    must restate a caller-supplied chart and never compute one itself."""
    from agent.astro import chart_facts, pipeline
    chart = {
        "house_lord_mapping": [{"house": h, "sign": f"S{h}", "lord": f"L{h}",
                                "lord_in_house": h} for h in range(1, 13)],
        "lagna_chart": {"ascendant": "Sagittarius"},
        "planetary_positions": {"Mercury": {"house": 4, "sign": "Pisces",
                                            "dignity": "Debilitated"}},
        "navamsa": {"d9_lagna_sign": "Gemini",
                    "placements": {
                        "Mercury": {"sign": "Virgo", "house": 4,
                                    "dignity": "Exalted"},
                        "Venus": {"sign": "Leo", "house": 3,
                                  "dignity": "Friendly"}}},
    }
    facts = chart_facts.build_chart_facts(chart)
    nav = facts["navamsa"]["placements"]
    assert nav["Mercury"] == {"sign": "Virgo", "house": 4, "dignity": "Exalted"}
    # the contested tail is filtered in D9 exactly as it is in D1
    assert "dignity" not in nav["Venus"]

    block = pipeline._fact_block(facts)
    assert "In the Navamsa (D9) divisional chart, whose ascendant is Gemini:" in block
    # the remaining Neecha Bhanga route, readable in one line
    assert "Mercury is in Virgo (D9 house 4) -- exalted there" in block


def test_no_navamsa_key_when_the_caller_supplies_none():
    """Composition is the caller's job. Absent D9 is an honest absence, not an
    error, and must not leave an empty key behind."""
    from agent.astro import chart_facts, pipeline
    chart = {
        "house_lord_mapping": [{"house": h, "sign": f"S{h}", "lord": f"L{h}",
                                "lord_in_house": h} for h in range(1, 13)],
        "lagna_chart": {"ascendant": "Sagittarius"},
    }
    facts = chart_facts.build_chart_facts(chart)
    assert "navamsa" not in facts
    assert "Navamsa" not in pipeline._fact_block(facts)


def test_only_the_uncontested_dignity_tiers_are_restated():
    """S130 split. Exalted/Debilitated/Own Sign come from fixed tables locked in
    S21 from PVR Table 6. Friendly/Inimical/Neutral come from _FRIENDS, which is
    the genuinely contested part -- those must never reach the block."""
    from agent.astro import chart_facts
    chart = {
        "house_lord_mapping": [{"house": h, "sign": f"S{h}", "lord": f"L{h}",
                                "lord_in_house": h} for h in range(1, 13)],
        "lagna_chart": {"ascendant": "Sagittarius"},
        "planetary_positions": {
            "Sun": {"house": 4, "sign": "Pisces", "dignity": "Debilitated"},
            "Moon": {"house": 12, "sign": "Scorpio", "dignity": "Debilitated"},
            "Mars": {"house": 2, "sign": "Capricorn", "dignity": "Exalted"},
            "Mercury": {"house": 4, "sign": "Pisces", "dignity": "Friendly"},
            "Jupiter": {"house": 5, "sign": "Aries", "dignity": "Inimical"},
            "Venus": {"house": 6, "sign": "Taurus", "dignity": "Own Sign"},
            "Saturn": {"house": 1, "sign": "Sagittarius", "dignity": "Neutral"},
        },
    }
    pos = chart_facts.build_chart_facts(chart)["planet_positions"]
    assert pos["Moon"]["dignity"] == "Debilitated"
    assert pos["Mars"]["dignity"] == "Exalted"
    assert pos["Venus"]["dignity"] == "Own Sign"
    for contested in ("Mercury", "Jupiter", "Saturn"):
        assert "dignity" not in pos[contested], (
            f"{contested} carries a contested friendship tier into the block")


def test_neecha_bhanga_is_readable_off_the_block_without_inference():
    """The whole point of the S130 dignity + dispositor work: a debilitated
    planet and its dispositor's standing must be one read, not a cross-block
    lookup. Sulabh's chart: Moon debilitated in Scorpio, dispositor Mars exalted
    in Capricorn -- the textbook cancellation."""
    from agent.astro import pipeline
    facts = {
        "lord_house_map": {h: h for h in range(1, 13)},
        "ascendant_sign": "Sagittarius",
        "house_lords": {12: {"lord": "Mars", "sign": "Scorpio", "in_house": 2},
                        2: {"lord": "Saturn", "sign": "Capricorn", "in_house": 1}},
        "planet_positions": {
            "Moon": {"house": 12, "sign": "Scorpio", "dignity": "Debilitated"},
            "Mars": {"house": 2, "sign": "Capricorn", "dignity": "Exalted"}},
    }
    block = pipeline._fact_block(facts)
    assert "Moon is in house 12 (Scorpio) -- debilitated there." in block
    assert "Mars is in house 2 (Capricorn) -- exalted there." in block
    assert ("Moon is in Scorpio, whose lord is Mars; Mars is in Capricorn "
            "-- exalted there") in block


def test_aspects_capability_is_rendered_when_the_facts_carry_it():
    """Pin all three restated aspect fields plus the MUTUAL grouping. Mutual is
    the load-bearing one: a one-way aspect and a mutual one carry different
    doctrinal weight, and a benchmark answer for this chart rated a one-way
    aspect as a certain raja yoga by not distinguishing them."""
    from agent.astro import pipeline
    facts = {"lord_house_map": {h: h for h in range(1, 13)},
             "ascendant_sign": "Sagittarius",
             "aspects": {
                 "conjunctions": ["Sun conjunct Mercury (4th house)"],
                 "aspects_by_planet": {"Mars": [5, 8, 9], "Jupiter": [1, 9, 11]},
                 "aspected_by": {"Jupiter": ["Mars"], "Moon": ["Venus"],
                                 "Saturn": ["Ketu"], "Ketu": ["Saturn"]}}}
    block = pipeline._fact_block(facts)
    assert "Sun conjunct Mercury (4th house)" in block
    assert "Mars aspects houses 5, 8, 9" in block
    # the affliction check the benchmark missed by eye
    assert "Moon is aspected by Venus" in block
    # Mars->Jupiter is ONE-WAY here, so it must NOT appear as mutual
    assert "Planets that aspect EACH OTHER" in block
    assert "  Ketu and Saturn" in block
    assert "  Jupiter and Mars" not in block


def test_fact_block_stays_byte_identical_for_a_legacy_facts_dict():
    """Every S130 key is additive. A pre-S130 chart_facts dict must render
    exactly as it did, or replaying an old capture reports false diffs."""
    from agent.astro import pipeline
    legacy = {"lord_house_map": {h: ((h + 3) % 12) + 1 for h in range(1, 13)},
              "ascendant_sign": "Sagittarius"}
    block = pipeline._fact_block(legacy)
    assert "its lord is" not in block
    assert "Aspects and conjunctions" not in block
    assert "share a house" not in block
    assert block.count("its lord sits in house") == 12


def test_house_lords_capability_is_rendered_when_the_facts_carry_it():
    """house_lords claims TWO things: each house lord's own planet name, and
    the groupings that follow. Pin both -- the grouping is the half that exists
    to stop the Interpreter bridging twelve separate lines by itself."""
    from agent.astro import pipeline
    facts = {"lord_house_map": {1: 5, 4: 5, 9: 4, 10: 4,
                                **{h: h for h in (2, 3, 5, 6, 7, 8, 11, 12)}},
             "ascendant_sign": "Sagittarius",
             "house_lords": {1: {"lord": "Jupiter", "sign": "Sagittarius", "in_house": 5},
                             4: {"lord": "Jupiter", "sign": "Pisces", "in_house": 5},
                             9: {"lord": "Sun", "sign": "Leo", "in_house": 4},
                             10: {"lord": "Mercury", "sign": "Virgo", "in_house": 4}}}
    block = pipeline._fact_block(facts)
    assert "its lord is Sun" in block
    assert "House 9 (Leo)" in block
    # the Dharma-Karmadhipati co-location, STATED rather than left to infer
    assert "the lords of houses 9th, 10th are all in house 4" in block
    # multi-rulership -- the benchmark answer itself missed Venus ruling 6 AND 11
    assert "Jupiter rules houses 1 and 4" in block


def test_every_requirement_names_a_capability_the_block_does_not_yet_have():
    for req in CG.REQUIREMENTS:
        assert req.needs not in CG.FACT_BLOCK_PROVIDES, (
            f"requirement {req.id} guards {req.needs!r}, which the fact block "
            "already provides -- it can never fire; delete it or fix the key"
        )
        assert req.domains or req.time_scopes, f"{req.id} can never trigger"
        assert req.user_message.strip(), f"{req.id} has no user message"


# ── the answerable case: gate must stay out of the way ─────────────────────

@pytest.mark.parametrize("domains", [
    ["career"], ["marriage"], ["health", "longevity"],
    ["wealth", "property", "children"], ["planetary_nature"],
])
def test_non_timing_questions_pass_through_untouched(domains):
    plan = _plan(domains)
    v = CG.assess(plan)
    assert v.refuse_outright is False
    assert v.declined == []
    assert v.dropped_domains == []
    assert v.plan is plan, "an unaffected plan must be passed through, not copied"


# ── the cases that FLIPPED at S141: timing is now answerable ───────────────
# Before S141 these were DECLINED because the fact block carried no dates. Now
# dasha_periods is in the block and REQUIREMENTS is empty, so the gate declines
# nothing -- every timing case passes through. Rewritten from the pre-dasha
# contract; the pre-dasha assertions are what this change deliberately inverts.

def test_marriage_plus_timing_now_answers_both():
    """'What does my chart say about marriage, and when?' -- both halves answer
    now that the dasha timeline is in the fact block (S141). Was: timing dropped,
    marriage kept, one decline message."""
    plan = _plan(["marriage", "timing_dasha"], time_scope="future")
    v = CG.assess(plan)

    assert v.refuse_outright is False
    assert v.declined == []
    assert v.dropped_domains == []
    assert v.plan is plan, "an answerable plan passes through untouched, not copied"
    assert v.plan.domains == ["marriage", "timing_dasha"]


def test_timing_only_question_now_answers():
    """'When will I marry?' planned as timing alone -- answerable now, not refused."""
    plan = _plan(["timing_dasha"], time_scope="future")
    v = CG.assess(plan)

    assert v.refuse_outright is False
    assert v.declined == []
    assert v.dropped_domains == []
    assert v.plan.domains == ["timing_dasha"]


def test_future_time_scope_no_longer_triggers_a_decline():
    """'How will my career go next year?' -- a future scope no longer draws a
    'we have no dates' decline (S141): dates ARE available now."""
    plan = _plan(["career"], time_scope="future")
    v = CG.assess(plan)

    assert v.declined == []
    assert v.refuse_outright is False
    assert v.plan.domains == ["career"]
    assert v.dropped_domains == []


def test_specific_period_time_scope_no_longer_triggers():
    v = CG.assess(_plan(["wealth"], time_scope="specific_period"))
    assert v.declined == []
    assert v.refuse_outright is False


@pytest.mark.parametrize("scope", ["none", "past", "present"])
def test_non_forward_time_scopes_do_not_trigger(scope):
    v = CG.assess(_plan(["career"], time_scope=scope))
    assert v.declined == []
    assert v.refuse_outright is False


# ── growth path: a widened fact block silences the gate automatically ──────

def test_a_provided_capability_is_never_declined():
    """The growth-path property, now the live one (S141): a fact class the block
    provides is never declined. dasha_periods landed for real, so this holds with
    the default provides too, not just a simulated-widened set."""
    widened = CG.FACT_BLOCK_PROVIDES | {"dasha_periods"}
    plan = _plan(["marriage", "timing_dasha"], time_scope="future")

    v = CG.assess(plan, provides=widened)

    assert v.declined == []
    assert v.refuse_outright is False
    assert v.plan is plan
    assert v.plan.domains == ["marriage", "timing_dasha"]


# ── structural guards ──────────────────────────────────────────────────────

def test_empty_domains_with_forward_scope_passes_the_gate_now():
    """S141: with REQUIREMENTS empty the gate declines nothing, so it no longer
    refuses an empty-domains plan -- that refusal now belongs to build_from_plan
    ('no domains planned'), which still fires downstream. The gate's job is only
    to narrow to what the block supports, and an empty plan needs no narrowing."""
    v = CG.assess(_plan([], time_scope="future"))
    assert v.refuse_outright is False
    assert v.declined == []


def test_non_plan_input_raises_loudly():
    with pytest.raises(TypeError, match="planner.Plan"):
        CG.assess({"domains": ["career"], "time_scope": "none"})


def test_verdict_carries_gate_version():
    v = CG.assess(_plan(["career"]))
    assert v.gate_version == CG.CAPABILITY_GATE_VERSION


def test_requirement_ids_are_unique():
    ids = [r.id for r in CG.REQUIREMENTS]
    assert len(ids) == len(set(ids))


def test_gate_makes_no_llm_call():
    """Deterministic by construction -- no transport import anywhere."""
    import ast
    import inspect
    tree = ast.parse(inspect.getsource(CG))
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            names.append(node.module or "")
    for n in names:
        assert "openai" not in n.lower(), "the capability gate must never call a model"


# ── muhurta (S147): the horizon clarification + the fact render ─────────────

def _muhurta_plan(domains, *, muhurta, horizon):
    # Migrated S151: muhurta is routed via the `muhurta` CAPABILITY, not a bool flag.
    return Plan(
        question="q", domains=list(domains), houses=[1], whose_chart="self",
        time_scope="none", in_scope=bool(domains), reasoning="r",
        capabilities=(["muhurta"] if muhurta else []), muhurta_horizon=horizon,
    )


def test_muhurta_without_horizon_passes_clean_now():
    """S147: muhurta defaults to a 2-year scan from now in the pipeline, so the
    gate no longer asks for a horizon -- a muhurta question passes undeclined."""
    v = CG.assess(_muhurta_plan(["marriage"], muhurta=True, horizon=None))
    assert v.declined == [] and v.refuse_outright is False
    assert "marriage" in v.plan.domains


def test_muhurta_only_without_horizon_also_passes_clean():
    v = CG.assess(_muhurta_plan([], muhurta=True, horizon=None))
    assert v.declined == [] and v.refuse_outright is False


def test_muhurta_flag_with_horizon_passes_the_gate():
    v = CG.assess(_muhurta_plan(["marriage"], muhurta=True,
                                horizon={"mode": "days", "value": 180}))
    assert v.declined == [] and v.refuse_outright is False


def test_plan_without_muhurta_attrs_is_unaffected():
    """A pre-S147 plan (no muhurta attributes) reads False/None and never
    triggers the clarification."""
    v = CG.assess(_plan(["career"]))
    assert all(i != "muhurta_needs_horizon" for i, _ in v.declined)


def test_muhurta_facts_render_when_present():
    from agent.astro import pipeline
    rec_best = {"start": "2026-11-12 03:00 UT", "end": "2026-11-12 09:00 UT",
                "tier": "TIER_1", "favorable_count": 2, "tithi": "Sukla Panchami",
                "yoga": "Siddha", "karana": "Bava", "warnings": ()}
    rec_early = {"start": "2026-10-20 06:00 UT", "end": "2026-10-20 12:00 UT",
                 "tier": "TIER_2", "favorable_count": 1, "tithi": "Sukla Dwitiya",
                 "yoga": "Shubha", "karana": "Taitila",
                 "warnings": ("Janma Tara",)}
    facts = {"lord_house_map": {h: 1 for h in range(1, 13)},
             "ascendant_sign": "Leo",
             "muhurta": {"searched": {"start": "2026-10-04 00:00 UT",
                                      "end": "2027-04-02 00:00 UT",
                                      "span_days": 180, "mode": "days",
                                      "capped": False},
                         "windows": [rec_best, rec_early],
                         "best": rec_best, "earliest_good": rec_early,
                         "none_found": False}}
    block = pipeline._fact_block(facts)
    assert "Muhurta (electional timing)" in block
    assert "BEST window:" in block and "2026-11-12 03:00 UT" in block
    assert "EARLIEST good window:" in block and "2026-10-20 06:00 UT" in block
    assert "Janma Tara" in block            # caution limb surfaced


def test_muhurta_none_found_renders_an_honest_message():
    from agent.astro import pipeline
    facts = {"lord_house_map": {h: 1 for h in range(1, 13)},
             "ascendant_sign": "Leo",
             "muhurta": {"searched": {"start": "2026-10-04 00:00 UT",
                                      "end": "2026-11-03 00:00 UT",
                                      "span_days": 30, "mode": "days",
                                      "capped": False},
                         "windows": [], "best": None, "earliest_good": None,
                         "none_found": True}}
    block = pipeline._fact_block(facts)
    assert "No auspicious window" in block
    assert "BEST window:" not in block


def test_muhurta_absent_renders_nothing():
    from agent.astro import pipeline
    facts = {"lord_house_map": {h: 1 for h in range(1, 13)},
             "ascendant_sign": "Leo"}
    assert "Muhurta (electional timing)" not in pipeline._fact_block(facts)


# ── S152 timeline fact classes: ingress / combustion / masa ────────────────
# Each rendered when chart_facts carries it, absent otherwise, and declared in
# FACT_BLOCK_PROVIDES (the growth-contract pin above already lists all three).

_BASE = {"lord_house_map": {h: 1 for h in range(1, 13)}, "ascendant_sign": "Leo"}


def test_ingress_capability_is_rendered_when_the_facts_carry_it():
    from agent.astro import pipeline
    assert "Upcoming planetary ingresses" not in pipeline._fact_block(dict(_BASE))
    with_ing = pipeline._fact_block(dict(_BASE, ingress={
        "window": {"start": "2026-10-17 00:00 UT", "end_date": "2029-10-21"},
        "events": [
            {"body": "Saturn", "date": "2027-05-31 12:00 UT",
             "from_sign": "Aquarius", "to_sign": "Pisces",
             "to_house_from_lagna": 8, "to_house_from_moon": 3,
             "retrograde": False},
        ]}))
    assert "Upcoming planetary ingresses" in with_ing
    assert "Saturn enters Pisces on 2027-05-31 12:00 UT" in with_ing
    assert "house 8 from the ascendant" in with_ing
    assert "house 3 from the Moon" in with_ing
    assert "Rahu/Ketu are NOT computed" in with_ing   # honest coverage note
    assert "ingress" in CG.FACT_BLOCK_PROVIDES


def test_combustion_capability_is_rendered_when_the_facts_carry_it():
    from agent.astro import pipeline
    assert "Combustion windows" not in pipeline._fact_block(dict(_BASE))
    with_comb = pipeline._fact_block(dict(_BASE, combustion={
        "window": {"start": "2026-10-17 00:00 UT", "end_date": "2027-11-21"},
        "windows": [
            {"planet": "Mercury", "start": "2026-10-20 00:00 UT",
             "end": "2026-11-02 00:00 UT", "ongoing": False,
             "retrograde_at_mid": True},
            {"planet": "Venus", "start": "2026-10-10 00:00 UT",
             "end": "2026-10-25 00:00 UT", "ongoing": True,
             "retrograde_at_mid": False},
        ]}))
    assert "Combustion windows" in with_comb
    assert "Mercury: 2026-10-20 00:00 UT to 2026-11-02 00:00 UT (retrograde)" in with_comb
    assert "CURRENTLY combust" in with_comb              # the ongoing Venus window
    assert "combustion" in CG.FACT_BLOCK_PROVIDES


def test_masa_names_a_standard_month_and_withholds_an_intercalary_one():
    from agent.astro import pipeline
    assert "Lunar month (masa) calendar" not in pipeline._fact_block(dict(_BASE))
    with_masa = pipeline._fact_block(dict(_BASE, masa={
        "window": {"start": "2026-10-17 00:00 UT", "end_date": "2027-11-21"},
        "current": {"start": "2026-10-10 15:50 UT", "end": "2026-11-09 00:00 UT",
                    "sankranti_count": 1, "name_sa": "Kartika", "masa_index": 7},
        "upcoming": [
            {"start": "2026-11-09 00:00 UT", "end": "2026-12-09 00:00 UT",
             "sankranti_count": 2, "name_sa": None, "masa_index": None},
        ]}))
    assert "Lunar month (masa) calendar" in with_masa
    assert "Current month -- Kartika:" in with_masa
    # intercalary month: name withheld, reported by count -- NEVER guessed
    assert "(intercalary -- name withheld)" in with_masa
    assert "sankranti_count 2" in with_masa
    assert "masa" in CG.FACT_BLOCK_PROVIDES


def test_timeline_classes_absent_render_nothing():
    from agent.astro import pipeline
    block = pipeline._fact_block(dict(_BASE))
    assert "Upcoming planetary ingresses" not in block
    assert "Combustion windows" not in block
    assert "Lunar month (masa) calendar" not in block


def test_friendship_capability_is_rendered_when_the_facts_carry_it():
    """S152 five-fold friendship fact class: rendered when present, absent
    otherwise, declared in FACT_BLOCK_PROVIDES (the growth-contract pin)."""
    from agent.astro import pipeline
    assert "Five-fold planetary friendship" not in pipeline._fact_block(dict(_BASE))
    with_fr = pipeline._fact_block(dict(_BASE, friendship={
        "signs": {"Sun": "Leo", "Saturn": "Aquarius"},
        "by_planet": {
            "Sun": {"Adhimitra": ["Moon"], "Mitra": ["Mars"], "Sama": [],
                    "Satru": [], "Adhisatru": ["Saturn"]},
            "Saturn": {"Adhimitra": [], "Mitra": ["Mercury"], "Sama": [],
                       "Satru": ["Sun"], "Adhisatru": []},
        }}))
    assert "Five-fold planetary friendship" in with_fr
    # S153 fidelity fix: ALL five tiers render every time, empties as "none"
    # (the pre-S153 omit-empty render let the interpreter back-fill a missing
    # "friend" slot out of the neutral planets -- a live-run mis-binning).
    assert ("Sun (in Leo) -- great friend: Moon; friend: Mars; neutral: none; "
            "enemy: none; bitter enemy: Saturn") in with_fr
    assert ("Saturn (in Aquarius) -- great friend: none; friend: Mercury; "
            "neutral: none; enemy: Sun; bitter enemy: none") in with_fr
    assert "friendship" in CG.FACT_BLOCK_PROVIDES


def test_yogini_capability_is_rendered_with_phase_resolved_at_answer_time():
    """S152 Yogini MD fact class: rendered when present, phase (past/current/
    future) computed against today at render time. Dates chosen far enough apart
    that the phase marking is stable on any plausible run date."""
    from agent.astro import pipeline
    assert "Yogini dasha" not in pipeline._fact_block(dict(_BASE))
    with_yog = pipeline._fact_block(dict(_BASE, yogini={"mahadashas": [
        {"lord": "Mercury", "yogini": "Bhadrika", "start": "1990-01-01",
         "end": "1995-01-01", "years": 5},
        {"lord": "Saturn", "yogini": "Ulka", "start": "2000-01-01",
         "end": "2200-01-01", "years": 6},          # spans any plausible 'today'
        {"lord": "Venus", "yogini": "Siddha", "start": "2300-01-01",
         "end": "2307-01-01", "years": 7},
    ]}))
    assert "Yogini dasha (36-year cycle" in with_yog
    assert "Mercury (Bhadrika) 1990-01-01 to 1995-01-01 [past]" in with_yog
    assert "Saturn (Ulka) 2000-01-01 to 2200-01-01 [CURRENT]" in with_yog
    assert "Venus (Siddha) 2300-01-01 to 2307-01-01 [future]" in with_yog
    assert "yogini" in CG.FACT_BLOCK_PROVIDES


def test_narayana_capability_is_rendered_with_phase_resolved_at_answer_time():
    """S153 Narayana rasi dasa: rendered when present, phase resolved against
    today at render time. Dates chosen so the phase marking is stable."""
    from agent.astro import pipeline
    assert "Narayana dasa" not in pipeline._fact_block(dict(_BASE))
    with_nar = pipeline._fact_block(dict(_BASE, narayana={
        "seed": "Sagittarius", "progression_case": "saturn",
        "mahadashas": [
            {"rasi": "Sagittarius", "lord": "Jupiter", "years": 4, "cycle": 1,
             "start": "1990-01-01", "end": "1994-01-01"},
            {"rasi": "Capricorn", "lord": "Saturn", "years": 6, "cycle": 1,
             "start": "2000-01-01", "end": "2200-01-01"},   # spans any 'today'
            {"rasi": "Aquarius", "lord": "Saturn", "years": 7, "cycle": 2,
             "start": "2300-01-01", "end": "2307-01-01"},
        ]}))
    assert "Narayana dasa (Jaimini rasi dasa" in with_nar
    assert "Sagittarius (lord Jupiter, 4y) 1990-01-01 to 1994-01-01 [past]" in with_nar
    assert "Capricorn (lord Saturn, 6y) 2000-01-01 to 2200-01-01 [CURRENT]" in with_nar
    assert "Aquarius (lord Saturn, 7y) 2300-01-01 to 2307-01-01 [future]" in with_nar
    assert "narayana" in CG.FACT_BLOCK_PROVIDES


def test_ashtottari_capability_is_rendered_with_phase_and_applicability():
    """S155 Ashtottari: MD + current-MD AD phases resolved against today, and the
    conditional applicability SURFACED as three criteria (never a pass/fail).
    Dates chosen so phase marking is stable on any plausible run date."""
    from agent.astro import pipeline
    assert "Ashtottari dasa" not in pipeline._fact_block(dict(_BASE))
    with_ash = pipeline._fact_block(dict(_BASE, ashtottari={
        "mahadashas": [
            {"lord": "Mercury", "years": 17, "start": "1990-01-01",
             "end": "1995-01-01"},                                    # past
            {"lord": "Jupiter", "years": 19, "start": "2000-01-01",
             "end": "2200-01-01",                                     # spans today
             "antardashas": [
                 {"lord": "Jupiter", "start": "2000-01-01", "end": "2003-01-01"},
                 {"lord": "Rahu", "start": "2020-01-01", "end": "2100-01-01"},
                 {"lord": "Venus", "start": "2150-01-01", "end": "2200-01-01"},
             ]},
            {"lord": "Venus", "years": 21, "start": "2300-01-01",
             "end": "2307-01-01"},                                    # future
        ],
        "applicability": {
            "criteria_met": 1, "criteria_evaluated": 3,
            "criteria": {
                "positional": {"applicable": False, "lagna_lord": "Jupiter",
                               "lagna_lord_house": 5, "rahu_house": 3},
                "paksha": {"applicable": True, "paksha": "Shukla",
                           "birth_period": "night"},
                "lagna_nakshatra": {"applicable": False, "lagna_nakshatra": "Mula"},
            },
        },
    }))
    assert "Ashtottari dasa (108-year, 8-lord CONDITIONAL nakshatra dasa)" in with_ash
    assert "Mercury (17y) 1990-01-01 to 1995-01-01 [past]" in with_ash
    assert "Jupiter (19y) 2000-01-01 to 2200-01-01 [CURRENT]" in with_ash
    assert "Venus (21y) 2300-01-01 to 2307-01-01 [future]" in with_ash
    # sub-periods only under the CURRENT MD, each phase-resolved.
    assert "sub-period Jupiter 2000-01-01 to 2003-01-01 [past]" in with_ash
    assert "sub-period Rahu 2020-01-01 to 2100-01-01 [CURRENT]" in with_ash
    # applicability surfaced as three criteria + a met-count, never a verdict.
    assert "Applicability -- 1 of 3 classical criteria met" in with_ash
    assert "positional: not met (lagna lord Jupiter in house 5; Rahu in house 3)" in with_ash
    assert "paksha: MET (Shukla paksha, night birth)" in with_ash
    assert "lagna nakshatra: not met (lagna in Mula)" in with_ash
    assert "ashtottari" in CG.FACT_BLOCK_PROVIDES


def test_varshaphal_capability_is_rendered_with_phase():
    """S156 Varshaphal: the annual chart renders its pravesh window, annual Lagna,
    Muntha, year-lord, Pancha-vargeeya bala, and the three dashas with each period
    phase-resolved against today. Dates chosen so phase marking is stable on any
    plausible run date. Absent when the facts carry no varshaphal."""
    from agent.astro import pipeline
    assert "Varshaphal" not in pipeline._fact_block(dict(_BASE))
    with_vp = pipeline._fact_block(dict(_BASE, varshaphal={
        "year": 2025, "completed_years": 37,
        "pravesh": "2025-04-05", "pravesh_end": "2026-04-06",
        "boundary_flag": False, "cast": "birthplace",
        "annual_lagna": {"sign": "Cancer", "degree": 6.49},
        "muntha": {"sign": "Capricorn", "house_from_lagna": 7},
        "year_lord": {"winner": "Venus", "rule_path": "benefic_aspect",
                      "candidates": []},
        "positions": {"Sun": {"sign": "Pisces", "degree": 22.52},
                      "Moon": {"sign": "Cancer", "degree": 6.96}},
        "pancha_vargeeya_bala": {"Venus": {"total": 12.5, "band": "strong"}},
        "dashas": {
            "mudda": [
                {"lord": "Saturn", "start": "1990-01-01", "end": "1995-01-01"},
                {"lord": "Mercury", "start": "2000-01-01", "end": "2200-01-01"},
                {"lord": "Ketu", "start": "2300-01-01", "end": "2307-01-01"},
            ],
            "yogini": [
                {"lord": "Mercury", "yogini": "Siddha",
                 "start": "2000-01-01", "end": "2200-01-01"},
            ],
        },
    }))
    assert "Varshaphal (Tajika annual chart) for the Varsha year 2025" in with_vp
    assert "Pravesh 2025-04-05 to 2026-04-06" in with_vp
    assert "Annual Lagna Cancer 6.49 deg; Muntha in Capricorn (house 7" in with_vp
    assert "Year-lord (Varshesha): Venus [rule: benefic_aspect]" in with_vp
    assert "Sun Pisces 22.52 deg" in with_vp
    assert "Venus 12.5 (strong)" in with_vp
    assert "Saturn 1990-01-01 to 1995-01-01 [past]" in with_vp
    assert "Mercury 2000-01-01 to 2200-01-01 [CURRENT]" in with_vp
    assert "Ketu 2300-01-01 to 2307-01-01 [future]" in with_vp
    # yogini periods carry the ruling-yogini name in parentheses.
    assert "Mercury (Siddha) 2000-01-01 to 2200-01-01 [CURRENT]" in with_vp
    assert "varshaphal" in CG.FACT_BLOCK_PROVIDES


def test_life_context_is_rendered_when_the_facts_carry_it():
    """A4 (S158): user-stated marital status renders as CONTEXT when present,
    is absent otherwise (byte-identity for a legacy dict), carries the
    do-not-forecast rule, and is declared in FACT_BLOCK_PROVIDES (growth pin)."""
    from agent.astro import pipeline
    assert "USER-STATED LIFE CONTEXT" not in pipeline._fact_block(dict(_BASE))
    with_lc = pipeline._fact_block(dict(_BASE, life_context={"marital_status": "married"}))
    assert "USER-STATED LIFE CONTEXT" in with_lc
    assert "marital status = married" in with_lc
    # the context-not-prediction rule is present (don't forecast marriage onset)
    assert "will marry" in with_lc
    assert "life_context" in CG.FACT_BLOCK_PROVIDES


def test_life_context_absent_or_empty_renders_nothing():
    """An empty/absent life_context must add no section (so a legacy facts dict
    stays byte-identical)."""
    from agent.astro import pipeline
    assert "USER-STATED LIFE CONTEXT" not in pipeline._fact_block(
        dict(_BASE, life_context={}))
    assert "USER-STATED LIFE CONTEXT" not in pipeline._fact_block(
        dict(_BASE, life_context={"marital_status": ""}))
