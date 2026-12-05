"""LLM nature reading (S180): mocked LLM, name-free cache, fail-open fallback."""
import pytest

from agent.astro import fact_store
from agent.astro.nature_teaser import (inject_name, llm_reading,
                                       parse_reading_sections)
from web import service

CHART = {
    "meta": {"jd_ut": 2451545.0, "asc_lon_sidereal": 100.0},
    "birth_details": {"name": "Ravi Kumar", "place": "Delhi", "dob": "d", "tob": "t"},
    "lagna_chart": {"ascendant": "Leo", "ascendant_lord": "Sun", "rasi": "Aries",
                    "nakshatra": "Ashwini", "nakshatra_pada": 1,
                    "nakshatra_lord": "Ketu"},
    "planetary_positions": {"Sun": {"house": 10, "sign": "Taurus"}},
    "dasha": {"current_mahadasha": {"lord": "Saturn", "end": "2030"},
              "current_antardasha": {"lord": "Mercury", "end": "Mar 2027"}},
}
CANNED = ("### Character\nYou are bold and warm.\n\n### How you come across\n"
          "People see steadiness.\n### Your mind & work\nSharp.\n")


class Birth:
    name = "Ravi Kumar"
    dob, tob, place = "1990-01-01", "10:00", "Delhi"
    birth_time_confident = True


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setattr(fact_store, "DEFAULT_CACHE_DIR", str(tmp_path))
    monkeypatch.setenv("ASTRO_NATURE_LLM", "1")
    monkeypatch.setattr(service, "calculate_chart", lambda *a, **k: CHART)
    monkeypatch.setattr(service, "format_kundali_context", lambda c: "K")
    monkeypatch.setattr(service.trace_log, "log_trace", lambda *a, **k: None)
    calls = []

    def fake(system, user, *, model, reasoning_effort):
        calls.append((system, user))
        return CANNED, {}
    monkeypatch.setattr(service, "llm_reading",
                        lambda chart: llm_reading(chart, llm=fake))
    return calls


def test_parse_sections():
    s = parse_reading_sections(CANNED)
    assert [x["title"] for x in s] == ["Character", "How you come across",
                                       "Your mind & work"]
    assert s[0]["body"] == "You are bold and warm."


def test_user_message_is_name_free(env):
    service.nature_teaser(Birth())
    assert "Ravi" not in env[0][1]


def test_cached_name_free_and_name_injected_and_single_call(env):
    v1 = service.nature_teaser(Birth())
    v2 = service.nature_teaser(Birth())
    assert len(env) == 1  # second call hit the cache
    assert v1["sections"][0]["body"].startswith("Ravi, You are bold")
    assert v2["sections"] == v1["sections"]
    cached = fact_store.load_nature_reading(v1["chart_id"])
    assert cached and "Ravi" not in str(cached)
    assert v1["signature"] and v1["disclaimer"] and "dasha" in v1


def test_llm_exception_falls_back(env, monkeypatch):
    def boom(chart):
        raise RuntimeError("down")
    monkeypatch.setattr(service, "llm_reading", boom)
    v = service.nature_teaser(Birth())
    assert v["sections"][0]["title"] == "Character"
    assert "Your Moon rides" in v["sections"][0]["body"]


def test_unparseable_output_falls_back(env, monkeypatch):
    monkeypatch.setattr(service, "llm_reading",
                        lambda c: llm_reading(c, llm=lambda *a, **k: ("no heads", {})))
    assert "Your Moon rides" in service.nature_teaser(Birth())["sections"][0]["body"]


def test_kill_switch(env, monkeypatch):
    monkeypatch.setenv("ASTRO_NATURE_LLM", "0")
    v = service.nature_teaser(Birth())
    assert env == [] and "Your Moon rides" in v["sections"][0]["body"]


def test_version_bump_invalidates(env, monkeypatch):
    service.nature_teaser(Birth())
    monkeypatch.setattr(fact_store, "READING_VERSION", fact_store.READING_VERSION + 1)
    service.nature_teaser(Birth())
    assert len(env) == 2


def test_inject_name_does_not_mutate():
    src = [{"title": "Character", "body": "x"}]
    assert inject_name(src, "Ravi Kumar")[0]["body"] == "Ravi, x"
    assert src[0]["body"] == "x" and inject_name(src, "")[0]["body"] == "x"
