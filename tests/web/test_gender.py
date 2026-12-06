"""Native gender (REQUIRED, male|female|other): plumbing-only contract.

Gender is native metadata. It must (1) be validated at the API edge, (2) reach
the interpreter ONLY as one fact line in the fact block, (3) never alter
chart_id, and (4) never let a cached nature reading cross genders.
"""
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from agent.astro import accounts, capability_gate, fact_store, pipeline
from web import service
from web.main import app
from web.models import BirthDetails

BASE = {"name": "T", "dob": "1990-01-01", "tob": "10:00", "place": "Delhi, India"}
CHART = {"meta": {"jd_ut": 2447893.9, "asc_lon_sidereal": 123.4},
         "birth_details": {"name": "T", "place": "Delhi", "dob": "d", "tob": "t"}}


# ---- model validation -------------------------------------------------------
@pytest.mark.parametrize("g", ["male", "female", "other"])
def test_birthdetails_accepts_the_three_values(g):
    assert BirthDetails(**BASE, gender=g).gender == g


@pytest.mark.parametrize("bad", [None, "", "M", "man", "Female", "nonbinary"])
def test_birthdetails_rejects_invalid_gender(bad):
    with pytest.raises(ValidationError):
        BirthDetails(**BASE, gender=bad)


def test_birthdetails_rejects_missing_gender():
    with pytest.raises(ValidationError):
        BirthDetails(**BASE)


def test_api_422_on_missing_or_bad_gender(monkeypatch, tmp_path):
    monkeypatch.setenv("ASTRO_NATURE_LLM", "0")
    c = TestClient(app)
    monkeypatch.setenv("ASTRO_DEV_LOGIN", "1")
    monkeypatch.setenv("ASTRO_ACCOUNTS_DB", str(tmp_path / "accounts.sqlite"))
    assert c.post("/api/auth/dev", json={"subject": "g"}).status_code == 200  # gated routes need login
    assert c.post("/api/teaser", json=BASE).status_code == 422
    assert c.post("/api/teaser", json={**BASE, "gender": "x"}).status_code == 422
    assert c.post("/api/today", json=BASE).status_code == 422
    friend = {**BASE, "gender": "male"}
    assert c.post("/api/friendship", json={"you": BASE, "friend": friend}).status_code == 422
    assert c.post("/api/marriage", json={"you": BASE, "partner": friend}).status_code == 422


# ---- fact block + growth contract ------------------------------------------
FACTS = {"lord_house_map": {h: 1 for h in range(1, 13)}, "ascendant_sign": "Leo"}


def test_fact_block_renders_one_neutral_gender_line_and_declares_it():
    block = pipeline._fact_block(FACTS, native_gender="female")
    assert "Native's stated gender: female." in block
    assert block.count("stated gender") == 1
    assert "native_gender" in capability_gate.FACT_BLOCK_PROVIDES


def test_fact_block_without_gender_is_byte_identical_to_legacy():
    legacy = pipeline._fact_block(FACTS)
    assert "gender" not in legacy.lower()
    assert pipeline._fact_block(FACTS, native_gender=None) == legacy
    assert pipeline._fact_block(FACTS, native_gender="bogus") == legacy


def test_gender_is_not_read_from_cached_chart_facts():
    """The chart_id-keyed cache must stay gender-independent: a stray key in
    chart_facts must NOT render; only the assembly-time argument does."""
    block = pipeline._fact_block(dict(FACTS, native_gender="male"))
    assert "stated gender" not in block


# ---- call path: request -> answer_question(native_gender=) ------------------
def test_service_answer_threads_gender_to_pipeline(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setenv("ASTRO_TRACE_SQLITE_PATH", str(tmp_path / "t.sqlite"))
    monkeypatch.setattr(service, "calculate_chart", lambda *a, **k: CHART)
    monkeypatch.setattr(service.fact_store, "load_or_build",
                        lambda cid, b, identity=None: {"f": 1})
    monkeypatch.setattr(service, "answer_question",
                        lambda q, f, **kw: seen.update(kw) or {"answer": "a"})
    b = BirthDetails(**BASE, gender="female")
    service.answer(b, "q?")
    assert seen["native_gender"] == "female"


# ---- chart_id is untouched by gender ---------------------------------------
def test_chart_id_independent_of_gender(monkeypatch):
    monkeypatch.setattr(service, "calculate_chart", lambda *a, **k: CHART)
    ids = {service._chart_and_id(BirthDetails(**BASE, gender=g))[1]
           for g in ("male", "female", "other")}
    assert len(ids) == 1 and ids != {None} and ids != {""}
    # and the key function itself has no gender input at all
    import inspect
    assert "gender" not in inspect.signature(fact_store.chart_identity_key).parameters
    assert (fact_store.chart_identity_key(2447893.9, 123.4, exact=True)
            == fact_store.chart_identity_key(2447893.9, 123.4, exact=True))


# ---- nature reading cache is gender-aware ----------------------------------
def test_nature_cache_never_crosses_genders(tmp_path):
    d = str(tmp_path)
    male = [{"title": "Character", "body": "male reading"}]
    assert fact_store.store_nature_reading("cid", male, cache_dir=d, gender="male")
    assert fact_store.load_nature_reading("cid", cache_dir=d, gender="male") == male
    assert fact_store.load_nature_reading("cid", cache_dir=d, gender="female") is None
    assert fact_store.load_nature_reading("cid", cache_dir=d, gender="other") is None
    assert fact_store.load_nature_reading("cid", cache_dir=d) is None  # legacy key
    assert (tmp_path / "cid.male.nature.json").exists()


def test_service_teaser_generates_per_gender_with_same_chart(monkeypatch, tmp_path):
    monkeypatch.setattr(fact_store, "DEFAULT_CACHE_DIR", str(tmp_path))
    monkeypatch.delenv("ASTRO_NATURE_LLM", raising=False)
    monkeypatch.setattr(service, "calculate_chart", lambda *a, **k: CHART)
    calls = []

    def fake_llm(chart, gender=None, **kw):
        calls.append(gender)
        return [{"title": "Character", "body": f"reading for {gender}"}]
    monkeypatch.setattr(service, "llm_reading", fake_llm)
    m = service._nature_reading(CHART, "cid", "male")
    f = service._nature_reading(CHART, "cid", "female")
    again = service._nature_reading(CHART, "cid", "male")
    assert m[0]["body"] == "reading for male"
    assert f[0]["body"] == "reading for female"
    assert again == m
    assert calls == ["male", "female"]  # second male request served from cache


def test_nature_bundle_carries_gender_only_as_a_fact():
    from agent.astro.nature_teaser import build_fact_bundle
    assert build_fact_bundle({}, "female")["stated_gender"] == "female"
    assert "stated_gender" not in build_fact_bundle({})


# ---- storage ----------------------------------------------------------------
def test_profile_stores_and_migrates_gender(monkeypatch, tmp_path):
    db = tmp_path / "accounts.sqlite"
    monkeypatch.setenv("ASTRO_ACCOUNTS_DB", str(db))
    # a pre-gender database (old user_profile schema) must upgrade in place
    import sqlite3
    c = sqlite3.connect(str(db))
    c.executescript("""CREATE TABLE user_profile (user_id TEXT PRIMARY KEY, name TEXT,
        dob TEXT, tob TEXT, place TEXT, birth_time_confident INTEGER NOT NULL DEFAULT 0,
        updated_at TEXT NOT NULL) STRICT;
        INSERT INTO user_profile VALUES('u1','A','d','t','p',1,'now');""")
    c.commit()
    c.close()
    old = accounts.get_profile("u1")
    assert old["gender"] == ""  # migrated, legacy row has no gender yet
    accounts.save_profile("u1", "A", "d", "t", "p", True, "other")
    assert accounts.get_profile("u1")["gender"] == "other"
    accounts.init_db()  # idempotent
