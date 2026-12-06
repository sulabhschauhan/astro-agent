"""Tests for the S182 #4 marriage per-koota interpreter (agent/astro/marriage_reading).

Pure + offline: the LLM is injected, so no network. Pins the deterministic
retrieval (MC compatibility doctrine, role-selected), the fact bundle, the
grounding (doctrine actually reaches the prompt), and the fail-open contract
(empty doctrine -> raises, so the web caller falls back to the deterministic
view).
"""
import pytest

from agent.astro import corpus_registry as CR
from agent.astro import marriage_reading as MR


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    monkeypatch.delenv(CR.MC_ENV_FLAG, raising=False)
    CR._reset_caches()
    yield
    CR._reset_caches()


def _facts():
    return {
        "total_score": 24.5, "max_score": 36, "band": "Marginal",
        "kootas": [
            {"koota": "varna", "label": "Varna", "covers": "work/ego harmony",
             "score": 1, "max": 1, "level": "supportive"},
            {"koota": "nadi", "label": "Nadi", "covers": "health & temperament",
             "score": 0, "max": 8, "level": "mindful"},
        ],
        "doshas": [], "mangal": {"mutual": False},
    }


# ── retrieval ────────────────────────────────────────────────────────────────

def test_collect_doctrine_empty_when_mc_off():
    assert MR.collect_koota_doctrine() == []


def test_collect_doctrine_has_koota_units_when_mc_on(monkeypatch):
    monkeypatch.setenv(CR.MC_ENV_FLAG, "1")
    CR._reset_caches()
    doc = MR.collect_koota_doctrine()
    assert doc, "expected MC compatibility doctrine when MC registered"
    ids = {d["unit_id"] for d in doc}
    assert "mc_p161_c2" in ids  # the Varna koota Note unit
    assert all(d["text"].strip() for d in doc)


# ── bundle ───────────────────────────────────────────────────────────────────

def test_build_koota_bundle_shape():
    b = MR.build_koota_bundle(_facts())
    assert b["total_score"] == 24.5 and b["max_score"] == 36
    assert [k["koota"] for k in b["kootas"]] == ["Varna", "Nadi"]
    assert b["kootas"][1]["level"] == "mindful"
    assert b["mangal_mutual"] is False


# ── llm_marriage_reading ─────────────────────────────────────────────────────

def test_reading_raises_without_doctrine():
    with pytest.raises(ValueError):
        MR.llm_marriage_reading(_facts(), [], llm=lambda *a, **k: ("x", {}))


def test_reading_parses_sections_and_grounds_on_doctrine():
    captured = {}

    def fake_llm(system, user, *, model, reasoning_effort):
        captured["system"] = system
        captured["user"] = user
        return ("### Varna\nYour work-and-ego side meshes well.\n"
                "### Nadi\nThis scored zero — an area worth a gentle conversation.\n"
                "### Overall\n24.5 out of 36; a workable picture to talk through."), {}

    doctrine = [{"unit_id": "mc_p161_c2", "text": "Notes: If the Varna of the bridegroom..."}]
    out = MR.llm_marriage_reading(_facts(), doctrine, llm=fake_llm)

    titles = [s["title"] for s in out["sections"]]
    assert titles == ["Varna", "Nadi", "Overall"]
    assert out["cited_units"] == ["mc_p161_c2"]
    # grounding: the doctrine text AND the computed scores reached the prompt
    assert "Notes: If the Varna" in captured["user"]
    assert "24.5" in captured["user"]
    assert reasoning_check(captured["system"])


def reasoning_check(system: str) -> bool:
    # the non-fatalistic + grounding instruction must be present
    return "NON-FATALISTIC" in system and "Muhurtha-Chinthamani" in system


def test_reading_raises_on_unparseable_llm_output():
    doctrine = [{"unit_id": "mc_x", "text": "doctrine"}]
    with pytest.raises(ValueError):
        MR.llm_marriage_reading(_facts(), doctrine,
                                llm=lambda *a, **k: ("no headings here", {}))
