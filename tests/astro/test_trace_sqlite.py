"""S174 Phase A -- SQLite telemetry sink tests. Offline, stdlib only (no LLM, no
swisseph). Covers the four Phase-A guarantees from the design doc §6:
concurrent-writer safety, the kill-switch, fail-open isolation, and JSONL/SQLite
rollup parity.

trace_rollup.py is loaded by file path (same pattern as test_trace_rollup.py) so
the test needs no package layout for the script.
"""
import importlib.util
import json
import sqlite3
import threading
from pathlib import Path

from agent.astro import trace_log

_TR_PATH = Path(__file__).resolve().parents[2] / "scripts" / "trace_rollup.py"
_spec = importlib.util.spec_from_file_location("trace_rollup", _TR_PATH)
tr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tr)


def _row_count(db: Path) -> int:
    conn = sqlite3.connect(str(db))
    try:
        return conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    finally:
        conn.close()


def _redirect(monkeypatch, tmp_path, backend):
    """Point both sinks at tmp and select a backend."""
    db = tmp_path / "telemetry.sqlite"
    trace_dir = tmp_path / "trace"
    monkeypatch.setenv("ASTRO_TRACE_SQLITE_PATH", str(db))
    monkeypatch.setenv("ASTRO_TRACE_BACKEND", backend)
    monkeypatch.setenv("ASTRO_TRACE_LOG", "1")
    monkeypatch.setattr(trace_log, "_TRACE_DIR", trace_dir)
    return db, trace_dir


def test_sqlite_sink_writes_and_round_trips(monkeypatch, tmp_path):
    db, _ = _redirect(monkeypatch, tmp_path, "sqlite")
    result = {"model": "gpt-6-luna", "refused": False,
              "usage": {"prompt_tokens": 100, "cost_usd": 0.01}, "trace": {}}
    path = trace_log.log_trace("run-1", "will I travel?", result, user_id="u1")
    assert path == db
    assert _row_count(db) == 1
    conn = sqlite3.connect(str(db))
    try:
        run_id, event, model, cost, question, user_id, payload = conn.execute(
            "SELECT run_id, event, model, cost_usd, question, user_id, payload "
            "FROM events").fetchone()
    finally:
        conn.close()
    assert run_id == "run-1" and event == "qa_turn" and model == "gpt-6-luna"
    assert cost == 0.01 and question == "will I travel?" and user_id == "u1"
    # payload is the exact record dict
    rec = json.loads(payload)
    assert rec["run_id"] == "run-1" and rec["outcome"] == "OK"
    assert rec["usage"]["cost_usd"] == 0.01


def test_backend_both_writes_both(monkeypatch, tmp_path):
    db, trace_dir = _redirect(monkeypatch, tmp_path, "both")
    trace_log.log_trace("run-b", "q", {"model": "m", "trace": {}})
    assert _row_count(db) == 1
    jsonl = list(trace_dir.glob("*.jsonl"))
    assert len(jsonl) == 1
    lines = [l for l in jsonl[0].read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(lines) == 1 and json.loads(lines[0])["run_id"] == "run-b"


def test_jsonl_only_creates_no_db(monkeypatch, tmp_path):
    db, trace_dir = _redirect(monkeypatch, tmp_path, "jsonl")
    trace_log.log_trace("run-j", "q", {"model": "m", "trace": {}})
    assert not db.exists()
    assert len(list(trace_dir.glob("*.jsonl"))) == 1


def test_kill_switch_writes_nothing(monkeypatch, tmp_path):
    db, trace_dir = _redirect(monkeypatch, tmp_path, "both")
    monkeypatch.setenv("ASTRO_TRACE_LOG", "0")
    assert trace_log.log_trace("run-off", "q", {"model": "m", "trace": {}}) is None
    assert not db.exists()
    assert not trace_dir.exists() or not list(trace_dir.glob("*.jsonl"))


def test_sqlite_failure_is_fail_open_and_does_not_break_jsonl(monkeypatch, tmp_path):
    """In 'both' mode a SQLite failure must NOT break the JSONL write or the turn:
    log_trace still returns the JSONL path and never raises."""
    db, trace_dir = _redirect(monkeypatch, tmp_path, "both")

    def boom(_rec):
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(trace_log, "_append_sqlite", boom)
    path = trace_log.log_trace("run-fo", "q", {"model": "m", "trace": {}})
    assert path is not None and path.suffix == ".jsonl" and path.exists()
    assert not db.exists()  # sqlite sink never succeeded, JSONL unaffected


def test_error_and_feedback_events_land_in_sqlite(monkeypatch, tmp_path):
    db, _ = _redirect(monkeypatch, tmp_path, "sqlite")
    trace_log.log_error("run-e", "q", ValueError("bad"), user_id="u")
    trace_log.log_feedback("run-e", "down", reason="wrong", user_id="u")
    conn = sqlite3.connect(str(db))
    try:
        rows = dict(conn.execute(
            "SELECT event, COUNT(*) FROM events GROUP BY event").fetchall())
        rating = conn.execute(
            "SELECT rating FROM events WHERE event='feedback'").fetchone()[0]
    finally:
        conn.close()
    assert rows == {"error": 1, "feedback": 1} and rating == "down"


def test_rollup_parity_jsonl_vs_sqlite(monkeypatch, tmp_path):
    """aggregate() over records read back from SQLite is identical to aggregate()
    over the source dicts -- the Phase-A cut-over guarantee."""
    db = tmp_path / "telemetry.sqlite"
    monkeypatch.setenv("ASTRO_TRACE_SQLITE_PATH", str(db))
    source = [
        {"event": "qa_turn", "run_id": "a", "outcome": "OK", "refused": False,
         "model": "gpt-6-luna", "usage": {"prompt_tokens": 30000, "cost_usd": 0.02},
         "plan_after_gate": {"domains": ["career", "wealth"]},
         "domain_filter": {"counts": {"kept_domain_match": 8,
                                      "kept_failsafe_untagged": 2}},
         "timings": {"plan": 0.2}, "caught_miss_rate_pct": 10.0,
         "ghost_citations": []},
        {"event": "qa_turn", "run_id": "b", "outcome": "GATE_REFUSED",
         "refused": True, "gate_refused_outright": True, "model": "gpt-6-luna",
         "usage": {"prompt_tokens": 500}, "ghost_citations": ["c1"]},
        {"event": "feedback", "run_id": "a", "ts": "2026-11-30T10:00:00+00:00",
         "rating": "up"},
        {"event": "error", "run_id": "z", "error_type": "ValueError"},
    ]
    for rec in source:
        trace_log._append_sqlite(rec)
    read, bad = tr.iter_records_sqlite(str(db))
    assert bad == 0 and len(read) == len(source)
    assert tr.aggregate(read) == tr.aggregate(source)


def test_concurrent_writers_lose_no_rows(monkeypatch, tmp_path):
    """The headline Phase-A fix: many writers, no lost/partial rows (the JSONL
    append cannot promise this across processes on Windows; SQLite WAL does)."""
    db, _ = _redirect(monkeypatch, tmp_path, "sqlite")
    n_threads, per_thread = 6, 40

    def worker(t: int):
        for i in range(per_thread):
            trace_log.log_trace(f"t{t}-{i}", "q", {"model": "m", "trace": {}})

    threads = [threading.Thread(target=worker, args=(t,)) for t in range(n_threads)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    assert _row_count(db) == n_threads * per_thread
    # every run_id is distinct and present -> nothing dropped or garbled
    conn = sqlite3.connect(str(db))
    try:
        ids = {r for (r,) in conn.execute("SELECT run_id FROM events")}
    finally:
        conn.close()
    assert ids == {f"t{t}-{i}" for t in range(n_threads) for i in range(per_thread)}
