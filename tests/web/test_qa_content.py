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
