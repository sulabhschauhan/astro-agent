"""Offline, LLM-free tests for the web layer (S174 Phase 1, S176 auth/credits)."""
import pytest
from fastapi.testclient import TestClient

from agent.astro import accounts
from web import service
from web.main import app

BIRTH = {"name": "T", "dob": "1990-01-01", "tob": "10:00", "place": "Delhi, India",
         "gender": "female"}
CHART = {"meta": {"jd_ut": 1.0, "asc_lon_sidereal": 2.0},
         "birth_details": {"name": "T", "place": "Delhi", "dob": "d", "tob": "t"}}


@pytest.fixture(autouse=True)
def _auth_env(monkeypatch, tmp_path):
    """Dev-login ON + a throwaway accounts DB for every test (no real data)."""
    monkeypatch.setenv("ASTRO_DEV_LOGIN", "1")
    monkeypatch.setenv("ASTRO_NATURE_LLM", "0")  # no live LLM in web tests
    monkeypatch.setenv("ASTRO_ACCOUNTS_DB", str(tmp_path / "accounts.sqlite"))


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
def anon_client():
    """A client with no session (not logged in)."""
    return TestClient(app)


@pytest.fixture
def client():
    """A logged-in client (dev-login), carrying the session cookie."""
    c = TestClient(app)
    r = c.post("/api/auth/dev", json={"subject": "tester"})
    assert r.status_code == 200 and r.json()["authenticated"]
    return c


def test_health(anon_client):
    assert anon_client.get("/health").json() == {"status": "ok"}


# ---- auth / credits (S176) --------------------------------------------------
def test_ask_requires_login(anon_client, calls):
    assert anon_client.post(
        "/api/ask", json={"birth": BIRTH, "question": "q?"}).status_code == 401


def test_chart_requires_login(anon_client, calls):
    assert anon_client.post("/api/chart", json=BIRTH).status_code == 401


def test_me_anon_vs_authed(anon_client, client):
    assert anon_client.get("/api/me").json()["authenticated"] is False
    me = client.get("/api/me").json()
    assert me["authenticated"] is True and me["dev_login_enabled"] is True
    assert me["balance"]["remaining_credits"] == accounts.FREE_GRANT_CREDITS


def test_dev_login_disabled_in_prod(anon_client, monkeypatch):
    monkeypatch.setenv("ASTRO_DEV_LOGIN", "0")
    assert anon_client.post(
        "/api/auth/dev", json={"subject": "x"}).status_code == 404


def test_ask_charges_credits(client, calls):
    # fake answer carries usage+model so a real cost is priced and charged
    calls["result"] = {"answer": "hi", "usage": {"prompt_tokens": 100000,
                       "completion_tokens": 3000, "cached_tokens": 0},
                       "model": "gpt-6-luna"}
    d = client.post("/api/ask", json={"birth": BIRTH, "question": "q"}).json()
    assert d["cost_usd"] and d["cost_usd"] > 0
    assert d["balance"]["used_credits"] > 0
    assert d["balance"]["remaining_credits"] < accounts.FREE_GRANT_CREDITS


def test_ask_out_of_credits_is_402(client, calls, monkeypatch):
    monkeypatch.setattr(accounts, "has_credits", lambda *a, **k: False)
    assert client.post(
        "/api/ask", json={"birth": BIRTH, "question": "q"}).status_code == 402


def test_ghost_cookie_is_401_not_402(client, calls):
    """S193: a session whose user_id no longer exists in the accounts DB (the DB was
    recreated/wiped after the cookie was issued) must be told to LOG IN AGAIN (401),
    never falsely reported 'out of credits' (402). Exercises the real
    accounts.user_exists path against a wiped DB."""
    import os
    import sqlite3
    # sanity: the logged-in user exists and /api/me is authenticated
    assert client.get("/api/me").json()["authenticated"] is True
    # make the cookie a GHOST: wipe the users table (simulates a DB recreate)
    conn = sqlite3.connect(os.environ["ASTRO_ACCOUNTS_DB"])
    try:
        conn.execute("DELETE FROM users")
        conn.commit()
    finally:
        conn.close()
    # /api/me now reports anonymous -> the SPA prompts a fresh login
    assert client.get("/api/me").json()["authenticated"] is False
    # /api/ask is 401 (identity), NOT a false 402 (credits)
    assert client.post(
        "/api/ask", json={"birth": BIRTH, "question": "q"}).status_code == 401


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
               "friend": {"name": "U", "gender": "male", "dob": "1991-02-02", "tob": "12:00",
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


_MARRIAGE_VIEW = {
    "headline": "27.5 / 36 \u2014 Preferable", "one_line": "x",
    "total_score": 27.5, "max_score": 36, "band": "Preferable",
    "kootas": [{"koota": "Nadi", "score": 8, "max": 8}],
    "mindful_areas": [], "mangal": [], "mangal_note": None,
    "caveats": ["not a verdict"], "people": {"a": {"name": "T"}},
}
MARRIAGE_BODY = {"you": BIRTH, "you_role": "bride",
                 "partner": {"name": "U", "gender": "male", "dob": "1991-02-02", "tob": "12:00",
                             "place": "Mumbai, India"}}


@pytest.fixture
def mcalls(monkeypatch):
    rec = {}
    monkeypatch.setattr(service, "calculate_chart", lambda *a, **k: CHART)

    def fake_build(a, b, a_role="groom", **k):
        rec["role"] = a_role
        return {"facts": 1}
    monkeypatch.setattr(service, "build_marriage_compatibility", fake_build)
    monkeypatch.setattr(service, "render_marriage_compatibility",
                        lambda facts: dict(_MARRIAGE_VIEW))
    monkeypatch.setattr(service.trace_log, "log_trace",
                        lambda *a, **k: rec.setdefault("trace", (a, k)))
    return rec


def test_marriage_requires_login_but_not_credits(anon_client, client, mcalls):
    """S182 (reverses S178 GATE #4): login-gated, deterministic, NOT charged."""
    assert anon_client.post("/api/marriage", json=MARRIAGE_BODY).status_code == 401
    assert "trace" not in mcalls
    from agent.astro import accounts
    before = accounts.get_balance(client.get("/api/me").json()["user_id"])
    r = client.post("/api/marriage", json=MARRIAGE_BODY)
    assert r.status_code == 200
    d = r.json()
    assert d["total_score"] == 27.5 and d["max_score"] == 36 and d["run_id"]
    assert mcalls["role"] == "bride" and "trace" in mcalls
    after = accounts.get_balance(client.get("/api/me").json()["user_id"])
    assert after == before


def test_marriage_bad_chart_is_400(client, mcalls, monkeypatch):
    def boom(*a, **k):
        raise ValueError("unknown place")
    monkeypatch.setattr(service, "calculate_chart", boom)
    assert client.post("/api/marriage", json=MARRIAGE_BODY).status_code == 400


def test_marriage_validation_422(client):
    assert client.post("/api/marriage", json={"you": BIRTH}).status_code == 422


# ---- free pre-login reveal (S178) -------------------------------------------
RICH_CHART = {
    "meta": {"jd_ut": 1.0, "asc_lon_sidereal": 2.0},
    "birth_details": {"name": "T", "place": "Delhi", "dob": "d", "tob": "t"},
    "lagna_chart": {"ascendant": "Sagittarius", "ascendant_lord": "Jupiter",
                    "rasi": "Scorpio", "nakshatra": "Vishakha",
                    "nakshatra_pada": 4, "nakshatra_lord": "Jupiter"},
    "planetary_positions": {"Jupiter": {"house": 5, "sign": "Aries", "dignity": "x"}},
    "dasha": {"current_mahadasha": {"lord": "Ketu", "start": "a", "end": "b"},
              "current_antardasha": {"lord": "Venus", "start": "c",
                                     "end": "28 Feb 2027"}},
}


def test_teaser_is_free_for_anonymous(anon_client, calls, monkeypatch):
    """S178: the reveal is NOT login-gated -- an anonymous visitor gets 200."""
    monkeypatch.setattr(service, "calculate_chart", lambda *a, **k: RICH_CHART)
    r = anon_client.post("/api/teaser", json=BIRTH)
    assert r.status_code == 200
    d = r.json()
    assert d["headline"] == "Vishakha Moon · Sagittarius rising"
    assert d["signature"]["gana"] == "Rakshasa"          # sourced GANA table
    assert any("Vishakha" in sec["body"] for sec in d["sections"])  # anchored, not Barnum
    assert any(sec["title"] == "Character" for sec in d["sections"])
    assert d["dasha_line"] and "Ketu" in d["dasha_line"]
    assert d["disclaimer"] and d["kundali"] == "KUNDALI"
    assert "score" not in d and "total" not in d         # never a number


def test_teaser_survives_sparse_chart(anon_client, calls):
    """A chart missing lagna_chart/dasha must not crash -- fields just drop."""
    r = anon_client.post("/api/teaser", json=BIRTH)  # calls -> minimal CHART
    assert r.status_code == 200
    d = r.json()
    assert d["sections"] == [] and d["headline"] is None and d["kundali"] == "KUNDALI"


def test_teaser_bad_chart_is_400(anon_client, monkeypatch):
    def boom(*a, **k):
        raise ValueError("unknown place")
    monkeypatch.setattr(service, "calculate_chart", boom)
    assert anon_client.post("/api/teaser", json=BIRTH).status_code == 400


def test_friendship_requires_login(anon_client, fcalls):
    """S182 (reverses S178 GATE #4): friendship is login-gated -- anon gets 401."""
    assert anon_client.post("/api/friendship", json=FRIEND_BODY).status_code == 401
    assert "trace" not in fcalls


# ---- Today / daily card (S178 Phase 3.1) ------------------------------------
TODAY_CHART = {
    "meta": {"asc_lon_sidereal": 250.0},
    "planetary_positions": {"Moon": {"longitude": 220.0}},
    "dasha": {"current_mahadasha": {"lord": "Ketu", "end": "2027"},
              "current_antardasha": {"lord": "Venus", "end": "28 Feb 2027"},
              "next_5_antardashas": [{"lord": "Sun"}]},
}
TODAY_BODY = {**BIRTH, "as_of": "2026-12-03"}


def test_today_requires_login(anon_client, client, calls, monkeypatch):
    """S182 (reverses S178 GATE #4): Today is login-gated (not credit-charged)."""
    monkeypatch.setattr(service, "calculate_chart", lambda *a, **k: TODAY_CHART)
    assert anon_client.post("/api/today", json=TODAY_BODY).status_code == 401
    r = client.post("/api/today", json=TODAY_BODY)
    assert r.status_code == 200
    d = r.json()
    assert d["date"] == "2026-12-03" and d["card"]["headline"]
    assert len(d["days_ahead"]) == 10
    assert "weather" in d["disclaimer"].lower()


def test_today_bad_chart_is_400(client, calls):
    """The minimal `calls` CHART lacks Moon longitude -> no Today view -> 400."""
    assert client.post("/api/today", json=TODAY_BODY).status_code == 400


def test_places_short_query_is_empty(client, monkeypatch):
    # < 3 chars short-circuits to [] without hitting the geocoder
    called = {"n": 0}
    monkeypatch.setattr(service, "geocode_place_candidates",
                        lambda *a, **k: called.__setitem__("n", called["n"] + 1) or [])
    assert client.get("/api/places", params={"q": "Lo"}).json() == []
    assert called["n"] == 0
