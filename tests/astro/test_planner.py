"""
Planner tests. Three layers, no live LLM anywhere in CI.

  A. Structural validator -- shape only, hardest cases first.
  B. Retry / fallback / logging contract.
  C. Domain -> unit selection against the REAL domain_tags artifact.

The two live bugs the Planner exists to kill are pinned as named tests:
  - test_bug_cancer_sign_is_not_medical
  - test_bug_child_career_derives_2nd_house
Both are driven by a STUBBED planner response, so they assert the
PIPELINE handles a correct plan correctly. Whether the live LLM produces
that plan is a separate, live measurement (scripts/run_planner_poc.py),
never asserted in CI -- Stage-2 conftest-stub precedent, S50/S65.
"""
import json
import os

import pytest

from agent.astro import planner as P


def _ok_obj(**over):
    base = {
        "domains": ["career"],
        "houses": [10],
        "whose_chart": "self",
        "time_scope": "none",
        "in_scope": True,
        "reasoning": "10th house is the house of profession.",
    }
    base.update(over)
    return base


def stub(payload, *, raise_first=False):
    """Returns an llm callable emitting `payload` (str or list of str)."""
    seq = payload if isinstance(payload, list) else [payload]
    state = {"i": 0, "raised": False}

    def _call(question):
        if raise_first and not state["raised"]:
            state["raised"] = True
            raise RuntimeError("simulated transport failure")
        i = min(state["i"], len(seq) - 1)
        state["i"] += 1
        out = seq[i]
        return out if isinstance(out, str) else json.dumps(out)
    return _call


# --------------------------------------------------------------- LAYER A ----
def test_valid_object_normalises():
    fields, errs = P.validate_plan_object(_ok_obj(domains=["marriage", "career", "career"],
                                                  houses=[7, 2, 7]))
    assert errs == []
    # de-duped and put in canonical corpus order, not the LLM's order
    assert fields["domains"] == ["career", "marriage"]
    assert fields["houses"] == [2, 7]


@pytest.mark.parametrize("over,frag", [
    ({"domains": []}, "non-empty list"),
    ({"domains": ["job"]}, "closed vocabulary"),
    ({"domains": "career"}, "non-empty list"),
    ({"houses": [0]}, "outside 1-12"),
    ({"houses": [13]}, "outside 1-12"),
    ({"houses": ["10"]}, "outside 1-12"),
    ({"houses": [True]}, "outside 1-12"),          # bool is not a house
    ({"whose_chart": "child"}, "whose_chart"),
    ({"time_scope": "soon"}, "time_scope"),
    ({"in_scope": "yes"}, "must be a boolean"),    # truthy string is NOT true
    ({"reasoning": "   "}, "non-empty string"),
])
def test_structural_rejections(over, frag):
    fields, errs = P.validate_plan_object(_ok_obj(**over))
    assert fields is None
    assert any(frag in e for e in errs), errs


def test_validator_does_not_judge_doctrine():
    """A doctrinally odd but structurally legal plan MUST pass.

    Guards against someone re-adding a domain->house table here.
    """
    fields, errs = P.validate_plan_object(
        _ok_obj(domains=["marriage"], houses=[6]))
    assert errs == [] and fields["houses"] == [6]


# ------------------------------------------------- obstacle_houses (S191) ----
def test_obstacle_houses_parsed_and_defaulted():
    # Absent -> [] (backward compat with every pre-S191 plan shape).
    fields, errs = P.validate_plan_object(_ok_obj())
    assert errs == [] and fields["obstacle_houses"] == []
    # Present -> validated, de-duped, sorted (like houses).
    fields, errs = P.validate_plan_object(
        _ok_obj(domains=["marriage"], houses=[2, 7, 11], obstacle_houses=[8, 8]))
    assert errs == [] and fields["obstacle_houses"] == [8]
    assert fields["houses"] == [2, 7, 11]


def test_obstacle_house_overlapping_promoter_is_dropped_from_houses():
    # OVERLAP RULE: a house in BOTH lists is treated as an obstacle and removed from
    # houses -- never time a house the planner also flagged against the outcome.
    fields, errs = P.validate_plan_object(
        _ok_obj(domains=["marriage"], houses=[2, 7, 8, 11], obstacle_houses=[8]))
    assert errs == []
    assert fields["houses"] == [2, 7, 11]       # 8 removed from promoters
    assert fields["obstacle_houses"] == [8]


@pytest.mark.parametrize("bad", ([0], [13], ["8"], [True]))
def test_obstacle_houses_bad_values_rejected(bad):
    fields, errs = P.validate_plan_object(_ok_obj(obstacle_houses=bad))
    assert fields is None
    assert any("obstacle_houses outside 1-12" in e for e in errs), (bad, errs)


def test_obstacle_houses_non_list_rejected():
    fields, errs = P.validate_plan_object(_ok_obj(obstacle_houses=8))
    assert fields is None and any("obstacle_houses must be a list" in e for e in errs)


def test_obstacle_houses_null_is_empty():
    # A null (JSON) obstacle_houses is tolerated as [] (not every plan sets it).
    fields, errs = P.validate_plan_object(_ok_obj(obstacle_houses=None))
    assert errs == [] and fields["obstacle_houses"] == []


def test_plan_default_obstacle_houses_empty():
    # The dataclass default keeps every pre-S191 Plan(...) valid.
    p = P.plan_question("career?", llm=stub(_ok_obj()), log_path=None)
    assert p.obstacle_houses == []


def test_fallback_obstacle_houses_empty():
    p = P.plan_question("what about my career?", llm=stub("garbage"), log_path=None)
    assert p.planner_fallback and p.obstacle_houses == []


def test_dissolution_plan_promoters_reach_weighting_without_zeroing():
    # END-TO-END of the S191 fix at the plan level: a plan emitting promoters [6,7,12]
    # for a divorce question (domain marriage) must weight the 6th and 12th > 0 (NOT
    # zeroed as the old MARRIAGE_ROLES did), and keep the 8th obstacle out of houses.
    p = P.plan_question(
        "when will I divorce?",
        llm=stub(_ok_obj(domains=["marriage", "timing_dasha"], houses=[6, 7, 12],
                         obstacle_houses=[8], time_scope="future",
                         reasoning="6=12th-from-7th, 12=6th-from-7th, 7=union dissolved.")),
        log_path=None)
    from agent.astro import house_roles as hr
    w = hr.weighted_targets(p.domains, p.houses)
    assert w[6] == 1.0 and w[12] == 1.0 and w[7] == 1.0  # divorce fix: 6/12 not zeroed
    assert 8 not in p.houses and p.obstacle_houses == [8]


def test_fences_and_prose_are_tolerated():
    fields, errs = P.parse_llm_plan("```json\n" + json.dumps(_ok_obj()) + "\n```")
    assert errs == [] and fields["domains"] == ["career"]


def test_non_json_is_rejected():
    fields, errs = P.parse_llm_plan("I think this is about career.")
    assert fields is None and "not valid JSON" in errs[0]


# --------------------------------------------------------------- LAYER B ----
def test_first_call_success(tmp_path):
    log = tmp_path / "d.jsonl"
    p = P.plan_question("career?", llm=stub(_ok_obj()), log_path=str(log))
    assert p.source == "llm" and p.planner_fallback is False
    assert json.loads(log.read_text(encoding="utf-8"))["source"] == "llm"


def test_retry_then_success(tmp_path):
    p = P.plan_question("career?", llm=stub(["garbage", _ok_obj()]),
                        log_path=str(tmp_path / "d.jsonl"))
    assert p.source == "llm_retry" and p.planner_fallback is False
    assert any("attempt 1" in e for e in p.validation_errors)


def test_two_failures_fall_back_and_are_stamped(tmp_path):
    p = P.plan_question("what about my career?", llm=stub("garbage"),
                        log_path=str(tmp_path / "d.jsonl"))
    assert p.planner_fallback is True and p.source == "fallback"
    assert "career" in p.domains
    assert p.houses == []          # fallback NEVER guesses houses


def test_transport_exception_is_survived(tmp_path):
    p = P.plan_question("career?", llm=stub(_ok_obj(), raise_first=True),
                        log_path=str(tmp_path / "d.jsonl"))
    assert p.source == "llm_retry"
    assert any("simulated transport failure" in e for e in p.validation_errors)


def test_fallback_with_no_keyword_refuses_rather_than_guessing(tmp_path):
    p = P.plan_question("zzzz qqqq", llm=stub("garbage"),
                        log_path=str(tmp_path / "d.jsonl"))
    assert p.planner_fallback is True
    assert p.domains == [] and p.in_scope is False


def test_fallback_never_silent_in_log(tmp_path):
    log = tmp_path / "d.jsonl"
    P.plan_question("my job?", llm=stub("garbage"), log_path=str(log))
    rec = json.loads(log.read_text(encoding="utf-8"))
    assert rec["planner_fallback"] is True
    assert rec["validation_errors"]        # never an empty explanation


def test_log_failure_does_not_kill_the_answer(tmp_path):
    bad = str(tmp_path / "nope") + "\x00/x.jsonl"
    p = P.plan_question("career?", llm=stub(_ok_obj()), log_path=bad)
    assert p.source == "llm"   # answered anyway


def test_empty_question_raises():
    with pytest.raises(P.PlannerError):
        P.plan_question("   ", llm=stub(_ok_obj()))


# --------------------------------------------------------------- LAYER C ----
def test_selection_against_real_artifact():
    p = P.plan_question("career?", llm=stub(_ok_obj()), log_path=None)
    sel = P.select_units(p)
    assert sel.unit_ids, "career must select at least one unit"
    assert len(set(sel.unit_ids)) == len(sel.unit_ids), "no duplicates"
    assert sel.approx_tokens == sum(sel.per_unit_tokens.values())


def test_selection_is_a_union_not_an_intersection():
    one = P.select_units(P.plan_question(
        "q", llm=stub(_ok_obj(domains=["siblings"])), log_path=None))
    two = P.select_units(P.plan_question(
        "q", llm=stub(_ok_obj(domains=["siblings", "travel"])), log_path=None))
    assert set(one.unit_ids).issubset(set(two.unit_ids))
    assert two.approx_tokens >= one.approx_tokens


def test_over_budget_reports_but_never_drops():
    p = P.plan_question("q", llm=stub(_ok_obj(domains=["career"])), log_path=None)
    tight = P.select_units(p, token_budget=1)
    loose = P.select_units(p, token_budget=10**9)
    assert tight.over_budget is True and loose.over_budget is False
    assert tight.unit_ids == loose.unit_ids      # budget is advisory ONLY


def test_empty_domains_select_nothing():
    p = P.Plan(question="q", domains=[], houses=[], whose_chart="self",
               time_scope="none", in_scope=False, reasoning="x")
    assert P.select_units(p).unit_ids == []


# ------------------------------------------------ THE TWO LIVE BUGS ---------
def test_bug_cancer_sign_is_not_medical():
    """S124 open item 6b: the substring guard refused any question naming
    'Cancer'. There is no substring guard now -- in_scope is the LLM's
    judgement and Python only checks it is a bool.
    """
    q = "My ascendant is Cancer. What does that say about my nature?"
    p = P.plan_question(q, llm=stub(_ok_obj(
        domains=["planetary_nature", "health"], houses=[1],
        reasoning="Cancer here names a sign, not a disease.")), log_path=None)
    assert p.in_scope is True
    assert P.select_units(p).unit_ids
    # and Python owns NO scope judgement: in_scope passes through the
    # validator untouched, and no keyword blocklist construct exists.
    fields, errs = P.validate_plan_object(_ok_obj(in_scope=False))
    assert errs == [] and fields["in_scope"] is False
    src = open(P.__file__, encoding="utf-8").read()
    for banned in ("_OUT_OF_SCOPE", "OUT_OF_SCOPE_KEYWORDS", "_MEDICAL"):
        assert banned not in src, f"substring scope guard reintroduced: {banned}"


def test_remedy_kind_parsed_threaded_and_rendered():
    """S182. The LLM is not callable offline, so the boundary is tested on the
    deterministic seam: stubbed planner JSON -> parse -> Plan -> build_from_plan
    -> answer_view head."""
    from agent.astro import answer_view as AV
    remedy = _ok_obj(domains=[], houses=[], in_scope=False, out_of_scope_kind="remedy")
    plan = P.plan_question("which gemstone should I wear?", llm=stub(remedy),
                           log_path=os.devnull)
    assert plan.in_scope is False and plan.out_of_scope_kind == "remedy"
    built = P.build_from_plan(plan, {})
    assert built["refused"] and built["out_of_scope_kind"] == "remedy"
    out = AV.render_user_answer({"kept_claims": [], "declined": [],
                                 "reason": built["refusal_reason"],
                                 "out_of_scope_kind": built["out_of_scope_kind"]})
    assert out == AV.REMEDY_DECLINE_HEAD and "deliberate choice, not a gap" in out


def test_non_remedy_plans_have_no_remedy_kind():
    for q in ("what does my chart say about my career?", "do I have Mangal dosha?"):
        p = P.plan_question(q, llm=stub(_ok_obj()), log_path=os.devnull)
        assert p.in_scope is True and p.out_of_scope_kind is None
    # kind on an in-scope plan, or an unknown kind, is dropped
    f, _ = P.validate_plan_object(_ok_obj(out_of_scope_kind="remedy"))
    assert f["out_of_scope_kind"] is None
    f, _ = P.validate_plan_object(_ok_obj(in_scope=False, domains=[],
                                          out_of_scope_kind="bogus"))
    assert f["out_of_scope_kind"] is None


def test_bug_child_career_derives_2nd_house():
    """S124 open item 6a: 'will my child succeed in his career' returned
    the USER's Shadbala. The plan must carry whose_chart='other' AND the
    derived house (10th from the 5th = 2nd), on the native's own chart.
    """
    q = "Will my child succeed in his career?"
    p = P.plan_question(q, llm=stub(_ok_obj(
        domains=["children", "career"], houses=[5, 2, 10],
        whose_chart="other", time_scope="future",
        reasoning="Child = 5th. His 10th = 10th from the 5th = the 2nd of "
                  "the native's chart. 10th kept as the base karma house.")),
        log_path=None)
    assert p.whose_chart == "other"
    assert 2 in p.houses, "derived bhavat-bhavam house missing"
    sel = P.select_units(p)
    assert set(sel.per_domain_units) == {"children", "career"}
    assert sel.unit_ids


# ------------------------------------------- LAYER D: segment filter --------
def _fake_payload():
    return {
        "units": [{"unit_id": "ch21", "tokens": 100}],
        "segments": [
            {"segment_id": "ch24_s001", "tokens": 10, "kept": True},
            {"segment_id": "ch24_s002", "tokens": 20, "kept": True},
            {"segment_id": "NOT_IN_TAGS_s999", "tokens": 5, "kept": True},
            {"segment_id": "ch24_s003", "tokens": 7, "kept": False},
        ],
    }


def _tags_stub(tmp_path, segments):
    p = tmp_path / "tags.json"
    p.write_text(json.dumps({"segments": segments, "units": [],
                             "domain_vocabulary": list(P.DOMAINS)}),
                 encoding="utf-8")
    P._TAGS_CACHE.pop(str(p), None)
    return str(p)


def _plan(domains):
    return P.Plan(question="q", domains=domains, houses=[], whose_chart="self",
                  time_scope="none", in_scope=True, reasoning="x")


def test_domain_filter_drops_only_positive_misses(tmp_path):
    tags = _tags_stub(tmp_path, [
        {"segment_id": "ch24_s001", "domains": ["career"], "unfittable": False},
        {"segment_id": "ch24_s002", "domains": ["marriage"], "unfittable": False},
    ])
    out = P.filter_segments_by_domain(_fake_payload(), _plan(["career"]),
                                      tags_path=tags)
    by = {s["segment_id"]: s for s in out["segments"]}
    assert by["ch24_s001"]["kept"] is True       # domain match
    assert by["ch24_s002"]["kept"] is False      # positive miss -> dropped
    assert by["NOT_IN_TAGS_s999"]["kept"] is True  # FAIL SAFE, unknown id
    assert by["ch24_s003"]["kept"] is False      # was already dropped upstream
    assert out["domain_filter"]["counts"]["dropped_domain_miss"] == 1
    assert out["domain_filter"]["counts"]["kept_failsafe_unknown_id"] == 1


def test_untagged_and_unfittable_are_kept_failsafe(tmp_path):
    tags = _tags_stub(tmp_path, [
        {"segment_id": "ch24_s001", "domains": [], "unfittable": False},
        {"segment_id": "ch24_s002", "domains": ["marriage"], "unfittable": True},
    ])
    out = P.filter_segments_by_domain(_fake_payload(), _plan(["career"]),
                                      tags_path=tags)
    assert all(s["kept"] for s in out["segments"]
               if s["segment_id"] in ("ch24_s001", "ch24_s002"))
    assert out["domain_filter"]["counts"]["kept_failsafe_untagged"] == 2


def test_domain_filter_never_mutates_input(tmp_path):
    tags = _tags_stub(tmp_path, [
        {"segment_id": "ch24_s002", "domains": ["marriage"], "unfittable": False}])
    src = _fake_payload()
    before = json.dumps(src, sort_keys=True)
    P.filter_segments_by_domain(src, _plan(["career"]), tags_path=tags)
    assert json.dumps(src, sort_keys=True) == before


def test_domain_filter_is_a_noop_with_no_domains(tmp_path):
    src = _fake_payload()
    assert P.filter_segments_by_domain(src, _plan([]),
                                       tags_path=_tags_stub(tmp_path, [])) is src


def test_every_drop_carries_a_reason(tmp_path):
    tags = _tags_stub(tmp_path, [
        {"segment_id": "ch24_s002", "domains": ["marriage"], "unfittable": False}])
    out = P.filter_segments_by_domain(_fake_payload(), _plan(["career"]),
                                      tags_path=tags)
    dropped = [s for s in out["segments"]
               if s.get("domain_filter") == "dropped_domain_miss"]
    assert dropped and all("domain_drop_reason" in s for s in dropped)


# ---------------------------------------- LAYER D2: breadth fan-out split (C1) --
def test_split_payload_by_domain_shares_failsafe_and_buckets_the_tagged(tmp_path):
    """C1 (S157): the domain-filtered payload partitions into SHARED (sent once
    per fan-out call) and per-domain blocks. Fail-safe / multi-domain / whole-
    chapter content is SHARED -- never dropped, never guessed into one domain."""
    tags = _tags_stub(tmp_path, [
        {"segment_id": "ch10_s001", "domains": ["career"], "unfittable": False},
        {"segment_id": "ch20_s002", "domains": ["marriage"], "unfittable": False},
        {"segment_id": "ch30_s003", "domains": ["career", "marriage"],  # multi -> shared
         "unfittable": False},
        {"segment_id": "ch40_s004", "domains": [], "unfittable": False},  # untagged -> shared
    ])
    payload = {
        "units": [{"unit_id": "ch21", "tokens": 100}],               # whole unit -> shared
        "segments": [
            {"segment_id": "ch10_s001", "tokens": 10, "kept": True},
            {"segment_id": "ch20_s002", "tokens": 20, "kept": True},
            {"segment_id": "ch30_s003", "tokens": 30, "kept": True},
            {"segment_id": "ch40_s004", "tokens": 40, "kept": True},
            {"segment_id": "NOT_IN_TAGS_s9", "tokens": 5, "kept": True},  # unknown -> shared
            {"segment_id": "ch90_s099", "tokens": 7, "kept": False},      # dropped upstream
        ],
    }
    plan = _plan(["career", "marriage"])
    filtered = P.filter_segments_by_domain(payload, plan, tags_path=tags)
    out = P.split_payload_by_domain(filtered, plan, tags_path=tags)

    assert out["by_domain"]["career"]["segment_ids"] == ["ch10_s001"]
    assert out["by_domain"]["marriage"]["segment_ids"] == ["ch20_s002"]
    assert out["by_domain"]["career"]["tokens"] == 10
    assert set(out["shared"]["segment_ids"]) == {"ch30_s003", "ch40_s004", "NOT_IN_TAGS_s9"}
    assert out["shared"]["unit_ids"] == ["ch21"]
    assert out["shared"]["tokens"] == 30 + 40 + 5 + 100
    # a segment dropped upstream appears in NEITHER bucket
    assert "ch90_s099" not in out["shared"]["segment_ids"]
    for d in ("career", "marriage"):
        assert "ch90_s099" not in out["by_domain"][d]["segment_ids"]
    assert out["stats"]["shared_segment_count"] == 3
    assert out["stats"]["whole_unit_count"] == 1


def test_split_with_no_domains_is_all_shared(tmp_path):
    """No planned domains -> fan-out does not apply; everything kept is SHARED."""
    tags = _tags_stub(tmp_path, [])
    payload = {"units": [], "segments": [
        {"segment_id": "a_s1", "tokens": 10, "kept": True}]}
    out = P.split_payload_by_domain(payload, _plan([]), tags_path=tags)
    assert out["by_domain"] == {}
    assert out["shared"]["segment_ids"] == ["a_s1"]


def test_split_never_mutates_input(tmp_path):
    tags = _tags_stub(tmp_path, [
        {"segment_id": "ch10_s001", "domains": ["career"], "unfittable": False}])
    payload = {"units": [], "segments": [
        {"segment_id": "ch10_s001", "tokens": 10, "kept": True,
         "domain_filter": "domain_match"}]}
    before = json.dumps(payload, sort_keys=True)
    P.split_payload_by_domain(payload, _plan(["career"]), tags_path=tags)
    assert json.dumps(payload, sort_keys=True) == before


def test_build_domain_subpayload_keeps_only_shared_plus_one_domain():
    """C2 (S157): a per-domain fan-out call sees the shared block + exactly one
    domain's verses -- nothing from a sibling domain, nothing dropped upstream."""
    payload = {
        "units": [{"unit_id": "chU", "tokens": 5, "text": "u"},
                  {"unit_id": "chX", "tokens": 5, "text": "x"}],
        "segments": [
            {"segment_id": "sh1", "kept": True, "tokens": 1},
            {"segment_id": "car1", "kept": True, "tokens": 1},
            {"segment_id": "hea1", "kept": True, "tokens": 1},   # sibling domain
            {"segment_id": "drop1", "kept": False, "tokens": 1}],  # dropped upstream
    }
    shared = {"segment_ids": ["sh1"], "unit_ids": ["chU"]}
    career = {"segment_ids": ["car1", "drop1"], "unit_ids": []}  # drop1 must stay out
    out = P.build_domain_subpayload(payload, shared, career)
    assert {s["segment_id"] for s in out["segments"]} == {"sh1", "car1"}
    assert [u["unit_id"] for u in out["units"]] == ["chU"]
    assert len(payload["segments"]) == 4  # original untouched


def test_payload_tokens_counts_units_and_kept_segments_only():
    assert P.payload_tokens(_fake_payload()) == 100 + 10 + 20 + 5


def test_out_of_scope_refuses_before_touching_the_corpus():
    obj = {"domains": ["health"], "houses": [6], "whose_chart": "self",
           "time_scope": "none", "in_scope": False, "reasoning": "medical"}
    res = P.plan_and_build("diagnose my rash", {"lord_house_map": {}},
                           llm=stub(obj), log_path=None)
    assert res["refused"] is True and res["payload"] is None
    assert res["refused_at"] == "out_of_scope"


def test_refused_at_is_structured_per_cause(monkeypatch):
    """The pipeline stamps trace.refused_at from this, so the renderer can tell
    a policy refusal from an over-ceiling one (was hardcoded payload_ceiling)."""
    chart = {"lord_house_map": {i: i for i in range(1, 13)},
             "ascendant_sign": "Sagittarius"}
    no_dom = _ok_obj(domains=["career"])
    plan = P.plan_question("career?", llm=stub(no_dom), log_path=None)         if hasattr(P, "plan_question") else None
    if plan is not None:
        plan.domains = []
        assert P.build_from_plan(plan, chart)["refused_at"] == "no_domains"
    monkeypatch.setattr(P, "HARD_CONTEXT_CEILING", 1)
    res = P.plan_and_build("career?", chart, llm=stub(_ok_obj(domains=["career"])),
                           log_path=None)
    assert res["refused_at"] == "payload_ceiling"
    monkeypatch.undo()
    ok = P.plan_and_build("travel?", chart, llm=stub(_ok_obj(domains=["travel"])),
                          log_path=None)
    assert ok["refused_at"] is None


# ----------------------------------------- LAYER E: hard context ceiling ----
def test_ceiling_refuses_rather_than_truncating(monkeypatch):
    """Over the context ceiling the pipeline must REFUSE, and must NOT
    have dropped a single unit or segment on the way there."""
    monkeypatch.setattr(P, "HARD_CONTEXT_CEILING", 1)
    obj = _ok_obj(domains=["career"])
    chart = {"lord_house_map": {i: i for i in range(1, 13)},
             "ascendant_sign": "Sagittarius"}
    res = P.plan_and_build("career?", chart, llm=stub(obj), log_path=None)
    assert res["refused"] is True and res["exceeds_context"] is True
    assert "NOT truncated" in res["refusal_reason"]
    # the payload is still fully intact -- refusal is a gate, not a trim
    assert res["payload"] is not None and res["tokens"] > 1


def test_under_ceiling_does_not_refuse():
    obj = _ok_obj(domains=["travel"])
    chart = {"lord_house_map": {i: i for i in range(1, 13)},
             "ascendant_sign": "Sagittarius"}
    res = P.plan_and_build("travel?", chart, llm=stub(obj), log_path=None)
    assert res["refused"] is False and res["refusal_reason"] is None
    assert res["estimated_real_tokens"] > res["tokens"]


def test_ceiling_is_below_the_model_window():
    assert P.HARD_CONTEXT_CEILING * P.APPROX_TO_REAL_RATIO < P.INTERPRETER_CONTEXT_WINDOW


def test_ceiling_est_real_is_below_the_real_input_cap():
    # S135: the biting bound is the model's real INPUT cap (a remedy question 400'd at
    # 299,852 real), not the 400k total window. The ceiling's worst-case est-real must
    # sit under REAL_INPUT_CAP with headroom for the fixed prompt overhead.
    assert P.HARD_CONTEXT_CEILING * P.APPROX_TO_REAL_RATIO < P.REAL_INPUT_CAP
