"""Phase-0 structured trace sink tests (S171). Pure logic -- no LLM, no swisseph."""
import json

from agent.astro import trace_log


class _Plan:
    domains = ["career"]
    houses = [10]
    time_scope = "future"
    whose_chart = "self"
    capabilities: list = []


def _stub_result() -> dict:
    return {
        "pipeline_version": "x",
        "plan": _Plan(),
        "model": "gpt-6-luna",
        "tokens": 9305,
        "usage": {"prompt_tokens": 33187, "completion_tokens": 200, "cost_usd": 0.01},
        "kept_claims": [{"a": 1}],
        "dropped_claims": [],
        "silent_on": [],
        "ghost_citations": [],
        "declined": [],
        "dropped_domains": [],
        "refused": False,
        "verifiability": {"caught_miss_rate_pct": 0.0},
        "trace": {
            "timings": {"plan": 0.1, "interpreter": 1.2},
            "plan_before_gate": {"domains": ["career"], "houses": [10]},
            "gate_refused_outright": False,
            "unit_ids": ["bphs1_ch2", "lal_kitab_dignity_states"],
            "per_domain_units": {"career": ["bphs1_ch2"]},
            "estimated_real_tokens": 33187,
            "over_budget": False,
            "payload": {
                "segments": [{"kept": True}, {"kept": False}],
                "units": [{"unit_id": "u1"}, {"unit_id": "u2"}],
                "domain_filter": {"kept_domain_match": 1},
            },
        },
    }


def test_record_is_pii_free():
    """Birth details must NEVER appear in the structural record (the PII boundary)."""
    cf = {"birth_details": {"dob": "1985-01-01", "tob": "00:30", "place": "Nowhere"}}
    rec = trace_log._record("rid123", "how strong are my planets?", _stub_result(), cf)
    blob = json.dumps(rec)
    for leak in ("1985-01-01", "00:30", "Nowhere", "dob", "tob"):
        assert leak not in blob, f"PII leak: {leak!r} in record"
    assert rec["run_id"] == "rid123"
    assert rec["chart_id"] and len(rec["chart_id"]) == 16
    assert rec["segments_total"] == 2 and rec["segments_kept"] == 1
    assert rec["whole_units"] == 2
    assert rec["model"] == "gpt-6-luna"
    assert rec["usage"]["prompt_tokens"] == 33187


def test_chart_id_stable_and_none_safe():
    cf = {"birth_details": {"dob": "1985-01-01"}}
    a = trace_log._record("r", "q", _stub_result(), cf)["chart_id"]
    b = trace_log._record("r", "q", _stub_result(), cf)["chart_id"]
    assert a == b
    assert trace_log._record("r", "q", _stub_result(), None)["chart_id"] is None


def test_log_trace_writes_one_jsonl_line(tmp_path, monkeypatch):
    monkeypatch.setattr(trace_log, "_TRACE_DIR", tmp_path)
    p = trace_log.log_trace("rid", "q", _stub_result(), {"birth_details": {"dob": "x"}})
    assert p is not None and p.exists()
    lines = p.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    json.loads(lines[0])  # valid JSON


def test_log_trace_never_raises_on_garbage(monkeypatch, tmp_path):
    monkeypatch.setattr(trace_log, "_TRACE_DIR", tmp_path)
    assert trace_log.log_trace("rid", "q", {}, None) is not None  # empty result, still fine


def test_disabled_returns_none(monkeypatch, tmp_path):
    monkeypatch.setattr(trace_log, "_TRACE_DIR", tmp_path)
    monkeypatch.setenv("ASTRO_TRACE_LOG", "0")
    assert trace_log.log_trace("rid", "q", _stub_result(), None) is None


def test_record_uses_passed_canonical_chart_id():
    """S172: a caller-supplied canonical chart_id is written verbatim, NOT
    re-derived (P-030: one identity, one owner). Event defaults to qa_turn."""
    cf = {"birth_details": {"dob": "1985-01-01"}}
    rec = trace_log._record("r", "q", _stub_result(), cf, chart_id="CANON0000000001",
                            user_id="u-42", versions={"schema_version": 8})
    assert rec["chart_id"] == "CANON0000000001"
    assert rec["event"] == "qa_turn"
    assert rec["outcome"] == "OK"
    assert rec["user_id"] == "u-42"
    assert rec["schema_version"] == 8
    assert rec["git_sha"] is None


def test_outcome_labels():
    """S172 terminal-disposition precedence, earliest stage first."""
    assert trace_log._record("r", "q", _stub_result(), None)["outcome"] == "OK"
    r = _stub_result(); r["trace"]["gate_refused_outright"] = True
    assert trace_log._record("r", "q", r, None)["outcome"] == "GATE_REFUSED"
    r = _stub_result(); r["trace"]["interpreter_refused"] = True
    assert trace_log._record("r", "q", r, None)["outcome"] == "INTERP_REFUSED"
    r = _stub_result(); r["trace"]["over_budget"] = True; r["refused"] = True
    assert trace_log._record("r", "q", r, None)["outcome"] == "OVER_BUDGET"
    r = _stub_result(); r["declined"] = ["career"]
    assert trace_log._record("r", "q", r, None)["outcome"] == "DECLINED"


def test_log_error_writes_joinable_error_row(tmp_path, monkeypatch):
    """S172 crash-invisibility fix: a crashed turn still writes ONE event=error
    row, joinable by run_id, carrying the exception type and NO chart_facts."""
    monkeypatch.setattr(trace_log, "_TRACE_DIR", tmp_path)
    p = trace_log.log_error("rid777", "why?", ValueError("boom"),
                            chart_id="CANON0000000001", user_id="u-9",
                            versions={"schema_version": 8})
    assert p is not None and p.exists()
    lines = p.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    rec = json.loads(lines[0])
    assert rec["event"] == "error"
    assert rec["outcome"] == "ERROR"
    assert rec["run_id"] == "rid777"
    assert rec["chart_id"] == "CANON0000000001"
    assert rec["user_id"] == "u-9"
    assert rec["schema_version"] == 8
    assert rec["error_type"] == "ValueError"
    assert "boom" in rec["error_msg"]


def test_log_error_disabled_returns_none(monkeypatch, tmp_path):
    monkeypatch.setattr(trace_log, "_TRACE_DIR", tmp_path)
    monkeypatch.setenv("ASTRO_TRACE_LOG", "0")
    assert trace_log.log_error("rid", "q", RuntimeError("x")) is None


def test_log_feedback_writes_feedback_row(tmp_path, monkeypatch):
    """S172: feedback is its own event row, joined to the turn by run_id."""
    monkeypatch.setattr(trace_log, "_TRACE_DIR", tmp_path)
    p = trace_log.log_feedback("rid55", "up", chart_id="CANON0000000001",
                               versions={"schema_version": 8})
    assert p is not None and p.exists()
    rec = json.loads(p.read_text(encoding="utf-8").strip())
    assert rec["event"] == "feedback"
    assert rec["run_id"] == "rid55"
    assert rec["rating"] == "up"
    assert rec["chart_id"] == "CANON0000000001"
    assert rec["schema_version"] == 8


def test_log_palm_reading_is_pii_free_structural(tmp_path, monkeypatch):
    """S172: palm capture folds into the stream as a PII-free structural row."""
    monkeypatch.setattr(trace_log, "_TRACE_DIR", tmp_path)
    p = trace_log.log_palm_reading(
        "rid88", flagged=["ring1_fail"], validation_passed=False,
        hands={"left": True, "right": False, "detail": False},
        supported=4, unsupported=1, absent=2, sources=3, claims=6)
    assert p is not None and p.exists()
    rec = json.loads(p.read_text(encoding="utf-8").strip())
    assert rec["event"] == "palm_reading"
    assert rec["run_id"] == "rid88"
    assert rec["validation_passed"] is False
    assert rec["hands"]["left"] is True
    assert rec["supported"] == 4 and rec["claims"] == 6
    assert rec["flagged"] == ["ring1_fail"]
