"""Offline, LLM-free tests for the web layer (S174 Phase 1)."""
import pytest
from fastapi.testclient import TestClient

from web import service
from web.main import app

BIRTH = {"name": "T", "dob": "1990-01-01", "tob": "10:00", "place": "Delhi, India"}
CHART = {"meta": {"jd_ut": 1.0, "asc_lon_sidereal": 2.0},
         "birth_details": {"name": "T", "place": "Delhi", "dob": "d", "tob": "t"}}


@pytest.fixture
def calls(monkeypatch):
    rec = {}
    monkeypatch.setattr(service, "calculate_chart", lambda *a, **k: CHART)
    monkeypatch.setattr(service, "format_kundali_context", lambda c: "KUNDALI")
    monkeypatch.setattr(service, "build_static_facts", lambda c: {"f": 1})
    monkeypatch.setattr(service.fact_store, "load_or_build",
                        lambda cid, fn, identity=None: {"f": 1})
    monkeypatch.setattr(service.fact_store, "chart_identity_key",
                        lambda *a, **k: "cid123")
    monkeypatch.setattr(service.trace_log, "log_trace",
                        lambda *a, **k: rec.setdefault("trace", (a, k)))
    monkeypatch.setattr(service.trace_log, "log_feedback",
                        lambda *a, **k: rec.setdefault("fb", (a, k)))

    def fake_answer(q, facts, **kw):
        rec["kw"] = kw
        return rec.get("result", {"answer": "hello", "expert_mode": True})
    monkeypatch.setattr(service, "answer_question", fake_answer)
    return rec


@pytest.fixture
def client():
    return TestClient(app)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_ask_happy(client, calls):
    r = client.post("/api/ask", json={"birth": BIRTH, "question": "q?"})
    assert r.status_code == 200
    d = r.json()
    assert d["answer"] == "hello" and d["run_id"] and d["chart_id"] == "cid123"
    assert d["refused"] is False
    assert calls["kw"]["expert"] is True
    assert "trace" in calls


def test_ask_refused(client, calls):
    calls["result"] = {"answer": "(no answer) x", "refused": True,
                       "declined": [("kp", "not computed")]}
    d = client.post("/api/ask", json={"birth": BIRTH, "question": "q"}).json()
    assert d["refused"] is True
    assert d["declined"] == [["kp", "not computed"]]


def test_ask_telemetry_failure_is_fail_open(client, calls, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("disk")
    monkeypatch.setattr(service.trace_log, "log_trace", boom)
    assert client.post("/api/ask", json={"birth": BIRTH, "question": "q"}).status_code == 200


def test_chart(client, calls):
    d = client.post("/api/chart", json=BIRTH).json()
    assert d == {"chart_id": "cid123", "kundali": "KUNDALI"}


def test_feedback(client, calls):
    r = client.post("/api/feedback", json={"run_id": "abc", "rating": "up"})
    assert r.json() == {"ok": True}
    assert calls["fb"][0][:2] == ("abc", "up")


def test_validation_422(client):
    assert client.post("/api/ask", json={"question": "q"}).status_code == 422


def test_places_suggestions(client, monkeypatch):
    monkeypatch.setattr(
        service, "geocode_place_candidates",
        lambda q, max_results=5: [{"display_name": "London, UK", "lat": 51.5, "lon": -0.12}])
    d = client.get("/api/places", params={"q": "London"}).json()
    assert d == [{"display_name": "London, UK", "lat": 51.5, "lon": -0.12}]


_FRIEND_VIEW = {
    "headline": "On mental rapport this friendship reads comfortable, and on "
                "temperament easy and warm.",
    "one_line": "A solid, comfortable friendship.",
    "core_signals": [{"koota": "GrahaMaitri", "valence": "good"},
                     {"koota": "Gana", "valence": "strong"}],
    "secondary_signals": [],
    "overlay_signals": [{"from": "a", "to": "b", "planet": "Moon", "house": 11,
                         "theme": "friends, gains and shared aspirations"}],
    "caveats": [],
    "disclaimer": "A constructed friendship reading.",
    "people": {"a": {"name": "T"}, "b": {"name": "U"}},
}


@pytest.fixture
def fcalls(monkeypatch):
    rec = {}
    monkeypatch.setattr(service, "calculate_chart", lambda *a, **k: CHART)
    monkeypatch.setattr(service, "build_friend_compatibility",
                        lambda *a, **k: {"facts": 1})
    monkeypatch.setattr(service, "render_friend_compatibility",
                        lambda facts: dict(_FRIEND_VIEW))
    monkeypatch.setattr(service.trace_log, "log_trace",
                        lambda *a, **k: rec.setdefault("trace", (a, k)))
    return rec


FRIEND_BODY = {"you": BIRTH,
               "friend": {"name": "U", "dob": "1991-02-02", "tob": "12:00",
                          "place": "Mumbai, India"}}


def test_friendship_happy(client, fcalls):
    r = client.post("/api/friendship", json=FRIEND_BODY)
    assert r.status_code == 200
    d = r.json()
    assert d["headline"] and d["one_line"] and d["run_id"]
    assert "score" not in d and "total" not in d  # no composite number ever
    assert d["overlay_signals"][0]["house"] == 11
    assert "trace" in fcalls


def test_friendship_bad_chart_is_400(client, fcalls, monkeypatch):
    def boom(*a, **k):
        raise ValueError("unknown place")
    monkeypatch.setattr(service, "calculate_chart", boom)
    assert client.post("/api/friendship", json=FRIEND_BODY).status_code == 400


def test_friendship_telemetry_fail_open(client, fcalls, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("disk")
    monkeypatch.setattr(service.trace_log, "log_trace", boom)
    assert client.post("/api/friendship", json=FRIEND_BODY).status_code == 200


def test_friendship_validation_422(client):
    # missing `friend` -> request validation error
    assert client.post("/api/friendship", json={"you": BIRTH}).status_code == 422


def test_places_short_query_is_empty(client, monkeypatch):
    # < 3 chars short-circuits to [] without hitting the geocoder
    called = {"n": 0}
    monkeypatch.setattr(service, "geocode_place_candidates",
                        lambda *a, **k: called.__setitem__("n", called["n"] + 1) or [])
    assert client.get("/api/places", params={"q": "Lo"}).json() == []
    assert called["n"] == 0
