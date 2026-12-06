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
            {"koota": "Varna", "label": "Varna (temperament & life outlook)",
             "covers": "how your inner outlook and sense of purpose line up",
             "score": 1, "max": 1, "level": "supportive"},
            {"koota": "Nadi", "label": "Nadi (health & progeny harmony)",
             "covers": "constitutional balance, often read for health and children",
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


# ── per-koota doctrine matching ──────────────────────────────────────────────

def test_match_doctrine_per_koota_focuses_by_name():
    doctrine = [
        {"unit_id": "mc_varna", "text": "Notes on Varna: the bridegroom's varna..."},
        {"unit_id": "mc_nadi", "text": "Notes on Nadi: the same Nadi gives zero..."},
        {"unit_id": "mc_other", "text": "An unrelated electional paragraph."},
    ]
    areas = MR.match_doctrine_per_koota(_facts(), doctrine)
    assert [a["koota"] for a in areas] == ["Varna", "Nadi"]
    # each koota got ONLY its own extract; the unrelated unit reached neither
    assert "Varna" in areas[0]["source"] and "Nadi" not in areas[0]["source"]
    assert "Nadi" in areas[1]["source"] and "unrelated" not in areas[1]["source"]
    # band word, never a number
    assert areas[0]["band"] == "strong"          # 1/1 supportive
    assert areas[1]["band"] == "an area to nurture"  # 0/8 mindful


# ── llm_marriage_reading ─────────────────────────────────────────────────────

def test_reading_raises_without_doctrine():
    with pytest.raises(ValueError):
        MR.llm_marriage_reading(_facts(), [], llm=lambda *a, **k: ("x", {}))


def test_reading_grounds_but_never_quotes_numbers_and_enriches_score():
    captured = {}

    def fake_llm(system, user, *, model, reasoning_effort):
        captured["system"] = system
        captured["user"] = user
        return ("### Varna (temperament & life outlook)\nYour outlooks line up well.\n"
                "### Nadi (health & progeny harmony)\nAn area worth a gentle talk.\n"
                "### Overall\nA warm, workable picture to discuss together."), {}

    doctrine = [{"unit_id": "mc_p161_c2", "text": "Notes: If the Varna of the bridegroom is higher..."}]
    out = MR.llm_marriage_reading(_facts(), doctrine, llm=fake_llm)

    titles = [s["title"] for s in out["sections"]]
    assert titles[0].startswith("Varna") and titles[-1] == "Overall"
    # grounding: the doctrine extract reached the prompt...
    assert "Notes: If the Varna" in captured["user"]
    # ...but the raw total/score number did NOT (band words only -> plain prose)
    assert "24.5" not in captured["user"] and "/ 36" not in captured["user"]
    assert "strong" in captured["user"]  # Varna band word
    # sections enriched with the score the UI shows (from facts, not the LLM text)
    varna = next(s for s in out["sections"] if s["title"].startswith("Varna"))
    assert varna["score"] == 1 and varna["max"] == 1
    overall = next(s for s in out["sections"] if s["title"] == "Overall")
    assert "score" not in overall
    # system prompt carries the non-fatalistic + no-quote guardrails
    assert "NON-FATALISTIC" in captured["system"]
    assert "do NOT quote" in captured["system"] or "never meet a word" in captured["system"]


def test_reading_raises_on_unparseable_llm_output():
    doctrine = [{"unit_id": "mc_x", "text": "Nadi doctrine"}]
    with pytest.raises(ValueError):
        MR.llm_marriage_reading(_facts(), doctrine,
                                llm=lambda *a, **k: ("no headings here", {}))
