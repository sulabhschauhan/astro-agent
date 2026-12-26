"""T2 full-content capture for the web ask path (offline, pipeline mocked)."""
import sqlite3
from types import SimpleNamespace

import pytest

from agent.astro import trace_log
from web import service

BIRTH = SimpleNamespace(name="T", dob="1990-01-01", tob="10:00",
                        place="Delhi", birth_time_confident=True)
CHART = {"meta": {"jd_ut": 1.0, "asc_lon_sidereal": 2.0},
         "birth_details": {"name": "T", "place": "Delhi", "dob": "d", "tob": "t"}}


@pytest.fixture
def wired(monkeypatch, tmp_path):
    db = tmp_path / "t.sqlite"
    monkeypatch.setenv("ASTRO_TRACE_SQLITE_PATH", str(db))
    monkeypatch.setenv("ASTRO_TRACE_BACKEND", "sqlite")
    monkeypatch.setenv("ASTRO_TRACE_LOG", "1")
    monkeypatch.setattr(service, "calculate_chart", lambda *a, **k: CHART)
    monkeypatch.setattr(service, "build_static_facts", lambda c: {"f": 1})
    monkeypatch.setattr(service.fact_store, "load_or_build",
                        lambda cid, b, identity=None: {"f": 1})
    monkeypatch.setattr(service.fact_store, "chart_identity_key",
                        lambda *a, **k: "cid1")
    monkeypatch.setattr(service, "answer_question", lambda *a, **k: {
        "answer": "Saturn is strong.", "model": "m",
        "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        "trace": {"unit_ids": ["u1"]}, "declined": []})
    return db


def _rows(db, sql):
    c = sqlite3.connect(str(db))
    try:
        return c.execute(sql).fetchall()
    finally:
        c.close()


def test_capture_writes_row_joined_to_t1(wired):
    r = service.answer(BIRTH, "When will I marry?", history=[{"q": "x"}])
    rows = _rows(wired, "select q.run_id, q.question, q.answer_text, q.payload_json "
                        "from qa_content q join events e on e.run_id=q.run_id")
    assert len(rows) == 1
    assert rows[0][0] == r["run_id"] and rows[0][1] == "When will I marry?"
    assert rows[0][2] == r["answer"] and "Delhi" in rows[0][3]


def test_nature_reveal_captures_full_content(wired, monkeypatch):
    """Every nature-reveal run keeps its birth input + served text + model, joined
    to its T1 event by run_id (scoped to the reveal; today/marriage/friend stay T1)."""
    monkeypatch.setenv("ASTRO_NATURE_LLM", "0")  # deterministic path, no live LLM
    monkeypatch.setattr(service, "format_kundali_context", lambda c: {})
    monkeypatch.setattr(service, "build_nature_teaser", lambda c: {
        "headline": "Rohini Moon", "summary": "Steady by instinct.",
        "sections": [{"title": "Character", "body": "You are grounded."}]})
    gbirth = SimpleNamespace(name="Surbhi", dob="1992-05-03", tob="08:30",
                             place="Pune", birth_time_confident=True, gender="female")
    service.nature_teaser(gbirth)
    rows = _rows(wired, "select q.run_id, q.question, q.answer_text, q.model, "
                        "q.payload_json from qa_content q "
                        "join events e on e.run_id=q.run_id")
    assert len(rows) == 1  # exactly one row, and it joins to its T1 event
    assert rows[0][1] == "[nature_teaser]"
    assert "Character" in rows[0][2] and "grounded" in rows[0][2]
    assert rows[0][3] == "deterministic_template"
    assert "Surbhi" in rows[0][4] and "Pune" in rows[0][4]


def test_capture_failure_is_fail_open(wired, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("disk full")
    monkeypatch.setattr(service.trace_log, "log_qa_content", boom)
    assert service.answer(BIRTH, "q")["answer"]


def test_kill_switch(wired, monkeypatch):
    monkeypatch.setenv("ASTRO_QA_CONTENT_CAPTURE", "0")
    service.answer(BIRTH, "q")
    assert trace_log.qa_content_enabled() is False
    assert _rows(wired, "select name from sqlite_master where name='qa_content'") == []


# ---- reproducible-by-reference (segment_ids / hashes / corpus_version) ----
def _payload(n):
    return {"segments": [{"segment_id": f"ch1_s{i:04d}", "text": f"t{i}", "kept": True}
                         for i in range(n)] +
                        [{"segment_id": "dropped", "text": "x", "kept": False}],
            "units": [{"unit_id": "u9", "text": "whole"}]}


def _ask_with(wired, monkeypatch, n=700, extra=None):
    res = {"answer": "A", "model": "m", "usage": {}, "declined": [],
           "trace": {"unit_ids": ["u1", "u9"], "payload": _payload(n),
                     "fact_block": "FB"}}
    monkeypatch.setattr(service, "answer_question", lambda *a, **k: res)
    return service.answer(BIRTH, "q")


def test_reference_columns_complete_and_populated(wired, monkeypatch):
    import json as _j
    _ask_with(wired, monkeypatch, n=700)  # > 500 cap of _shrink
    seg, units, ph, cv, pj = _rows(
        wired, "select segment_ids, unit_ids, payload_hash, corpus_version, "
               "payload_json from qa_content")[0]
    ids = _j.loads(seg)
    assert len(ids) == 700 and ids[-1] == "ch1_s0699" and "dropped" not in ids
    assert _j.loads(units) == ["u1", "u9"]
    assert ph and len(ph) == 64 and cv and len(cv) == 16
    assert len(_j.loads(pj)["segment_ids"]) == 700


def test_migration_idempotent_on_preexisting_table(wired, monkeypatch):
    c = sqlite3.connect(str(wired))
    c.execute("CREATE TABLE qa_content (run_id TEXT PRIMARY KEY, ts TEXT, chart_id TEXT,"
              " user_id TEXT, question TEXT, answer_text TEXT, refused INTEGER,"
              " declined TEXT, model TEXT, prompt_tokens INTEGER,"
              " completion_tokens INTEGER, cost_usd REAL, payload_json TEXT)")
    c.commit(); c.close()
    _ask_with(wired, monkeypatch, n=3)
    _ask_with(wired, monkeypatch, n=3)
    rows = _rows(wired, "select segment_ids from qa_content")
    assert len(rows) == 2 and all(r[0] for r in rows)


def test_hash_failure_is_fail_open(wired, monkeypatch):
    def boom(*a, **k):
        raise ValueError("hash boom")
    monkeypatch.setattr(trace_log, "corpus_payload_hash", boom)
    _ask_with(wired, monkeypatch, n=3)
    rows = _rows(wired, "select answer_text, payload_hash from qa_content")
    assert len(rows) == 1 and rows[0][0] and rows[0][1] is None
