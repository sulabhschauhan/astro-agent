"""Tests for the S183 #3 friendship interpreter (agent/astro/friendship_reading).

Pure + offline: the LLM is injected (no network). Pins the signal->prompt
translation, the no-number posture, section enrichment, and the fail-open
contract (no signals / unparseable output -> raises, so the web caller falls
back to the deterministic view).
"""
import pytest

from agent.astro import friendship_reading as FR


def _facts():
    return {
        "core_signals": [
            {"koota": "GrahaMaitri", "label": "Mental rapport", "valence": "strong",
             "meaning": "Strong mental and intellectual rapport.",
             "lords": ("Mars", "Jupiter")},
            {"koota": "Gana", "label": "Temperament", "valence": "friction",
             "meaning": "A real temperament clash -- patience will be needed.",
             "ganas": ("Rakshasa", "Deva")},
        ],
        "secondary_signals": [
            {"koota": "Tara", "label": "Mutual well-being", "valence": "good",
             "meaning": "Generally supportive birth-star placement."},
        ],
        "overlays": {"reliable": True, "signals": [
            {"from": "a", "to": "b", "planet": "Moon", "house": 11,
             "theme": "friends, gains and shared aspirations"}]},
        "people": {"a": {"name": "Asha"}, "b": {"name": "Ravi"}},
    }


def test_raises_without_signals():
    with pytest.raises(ValueError):
        FR.llm_friendship_reading({"core_signals": [], "secondary_signals": []},
                                  llm=lambda *a, **k: ("x", {}))


def test_prompt_translates_signals_and_overlays_no_number():
    cap = {}

    def fake_llm(system, user, *, model, reasoning_effort):
        cap["system"], cap["user"] = system, user
        return ("### Mental rapport\nYou think alike.\n"
                "### Temperament\nA rough edge.\n"
                "### Mutual well-being\nSupportive.\n"
                "### Shared circles\nYou land in each other's circle.\n"
                "### Overall\nWarm with effort."), {}

    out = FR.llm_friendship_reading(_facts(), llm=fake_llm)
    u = cap["user"]
    # signals reach the prompt in plain words (valence translated, meaning kept)
    assert "Mental rapport" in u and "easy and warm" in u
    assert "A real temperament clash" in u
    # ganas are glossed to plain words -- the raw Sanskrit token never reaches the prompt
    assert "intense, strong-willed" in u and "gentle, easygoing" in u
    assert "Rakshasa" not in u and "Deva" not in u
    # overlay rendered with names + plain planet role, not jargon
    assert "Asha brings emotional support into Ravi's world" in u
    # no score/number leaks into system or user
    for blob in (cap["system"], u):
        assert "/ 36" not in blob and "out of" not in blob.lower()
    assert "NOT invent one or imply any number" in cap["system"]


def test_sections_enriched_with_valence_overall_has_none():
    def fake_llm(system, user, *, model, reasoning_effort):
        return ("### Mental rapport\na\n### Temperament\nb\n### Overall\nc"), {}

    out = FR.llm_friendship_reading(_facts(), llm=fake_llm)
    mr = next(s for s in out["sections"] if s["title"] == "Mental rapport")
    assert mr["valence"] == "strong"
    temperament = next(s for s in out["sections"] if s["title"] == "Temperament")
    assert temperament["valence"] == "friction"
    overall = next(s for s in out["sections"] if s["title"] == "Overall")
    assert "valence" not in overall


def test_raises_on_unparseable_output():
    with pytest.raises(ValueError):
        FR.llm_friendship_reading(_facts(), llm=lambda *a, **k: ("no headings", {}))
