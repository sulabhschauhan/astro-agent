"""Phase-1 trace rollup tests (S171). Pure logic -- no LLM, no swisseph.

Loads scripts/trace_rollup.py by file path so the test needs no package layout.
"""
import importlib.util
from pathlib import Path

_MOD_PATH = Path(__file__).resolve().parents[2] / "scripts" / "trace_rollup.py"
_spec = importlib.util.spec_from_file_location("trace_rollup", _MOD_PATH)
tr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tr)


def _recs():
    return [
        {"refused": False, "over_budget": False, "model": "gpt-6-luna",
         "usage": {"prompt_tokens": 30000, "cost_usd": 0.02},
         "plan_after_gate": {"domains": ["career", "wealth"]},
         "domain_filter": {"planned_domains": ["career", "wealth"],
                           "counts": {"kept_domain_match": 8, "kept_failsafe_untagged": 2,
                                      "kept_yoga_tag": 2, "dropped_domain_miss": 1}},
         "timings": {"plan": 0.2, "interpreter": 2.0},
         "caught_miss_rate_pct": 10.0, "ghost_citations": []},
        {"refused": True, "gate_refused_outright": True, "over_budget": False,
         "model": "gpt-6-luna", "usage": {"prompt_tokens": 500},
         "plan_after_gate": {"domains": ["career"]},
         "domain_filter": {"counts": {"kept_domain_match": 0, "kept_failsafe_untagged": 0}},
         "timings": {"plan": 0.1}, "caught_miss_rate_pct": None,
         "ghost_citations": ["ch1_s1"]},
    ]


def test_aggregate_core_rates():
    s = tr.aggregate(_recs())
    assert s["runs"] == 2
    assert s["refused_pct"] == 50.0
    assert s["gate_refused_pct"] == 50.0
    assert s["over_budget_pct"] == 0.0
    assert s["ghost_citation_runs"] == 1


def test_routing_and_undertagging():
    s = tr.aggregate(_recs())
    domains = dict(s["top_domains"])
    assert domains["career"] == 2 and domains["wealth"] == 1
    seg = s["segment_sourcing"]
    assert seg["kept_domain_match"] == 8 and seg["kept_failsafe_untagged"] == 2
    assert seg["kept_yoga_tag"] == 2
    # 2 fail-safe of 12 kept (8 match + 2 failsafe + 2 yoga) = 16.7%
    assert seg["failsafe_untagged_pct_of_kept"] == 16.7


def test_cost_timings_caughtmiss():
    s = tr.aggregate(_recs())
    m = s["by_model"]["gpt-6-luna"]
    assert m["runs"] == 2 and round(m["cost_usd"], 2) == 0.02 and m["cost_known"] == 1
    assert s["stage_mean_seconds"]["plan"] == 0.15  # (0.2+0.1)/2
    assert s["caught_miss_rate_pct"] == {"mean": 10.0, "n": 1}


def test_empty_and_bad_lines_safe():
    assert tr.aggregate([])["runs"] == 0
    recs, bad = tr.iter_records([str(Path(__file__))])  # this .py is not JSONL
    assert bad >= 1 and recs == []
    # render must not raise on an empty summary
    tr.render(tr.aggregate([]), bad_lines=3)


def test_event_partition_and_feedback_dedup():
    """S172: metrics compute over qa_turn rows only; feedback dedups to the latest
    rating per run_id; palm/error rows are summarised separately."""
    recs = [
        {"event": "qa_turn", "run_id": "a", "outcome": "OK", "refused": False},
        {"event": "qa_turn", "run_id": "b", "outcome": "OVER_BUDGET",
         "refused": True, "over_budget": True},
        {"event": "feedback", "run_id": "a", "ts": "2026-11-30T10:00:00+00:00", "rating": "up"},
        {"event": "feedback", "run_id": "b", "ts": "2026-11-30T10:00:00+00:00", "rating": "down"},
        {"event": "feedback", "run_id": "b", "ts": "2026-11-30T11:00:00+00:00", "rating": "up"},
        {"event": "palm_reading", "run_id": "p", "validation_passed": False},
        {"event": "error", "run_id": "e", "error_type": "ValueError"},
        {"run_id": "old"},  # pre-event row defaults to qa_turn
    ]
    s = tr.aggregate(recs)
    assert s["runs"] == 3                      # 2 qa + 1 pre-event default
    assert s["total_records"] == 8
    assert s["by_event"]["feedback"] == 3
    # run b: down then later up -> up wins (last-write-wins by ts)
    assert s["feedback"]["rated"] == 2
    assert s["feedback"]["up"] == 2 and s["feedback"]["down"] == 0
    assert dict(s["outcome_distribution"]).get("OVER_BUDGET") == 1
    assert s["errors"]["count"] == 1 and s["errors"]["top_error_types"][0] == ("ValueError", 1)
    assert s["palm"]["count"] == 1 and s["palm"]["validation_failed"] == 1
    tr.render(s)  # must not raise


def test_down_by_outcome_join():
    """Thumbs-down joins to the answer's outcome (the improvement signal)."""
    recs = [
        {"event": "qa_turn", "run_id": "x", "outcome": "OK"},
        {"event": "feedback", "run_id": "x", "ts": "2026-11-30T10:00:00+00:00", "rating": "down"},
    ]
    s = tr.aggregate(recs)
    assert dict(s["feedback"]["down_by_outcome"]).get("OK") == 1
