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
    # MC is a permanent active book now; ensure the global kill-switch is off.
    monkeypatch.delenv(CR.CORPUS_MINIMAL_FLAG, raising=False)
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

def test_collect_doctrine_empty_under_minimal_corpus(monkeypatch):
    monkeypatch.setenv(CR.CORPUS_MINIMAL_FLAG, "1")
    CR._reset_caches()
    assert MR.collect_koota_doctrine() == []


def test_collect_doctrine_has_koota_units_by_default(monkeypatch):
    CR._reset_caches()
    doc = MR.collect_koota_doctrine()
    assert doc, "expected MC compatibility doctrine when MC registered"
    ids = {d["unit_id"] for d in doc}
    assert "mc_p161_c2" in ids  # the Varna koota Note unit
    assert all(d["text"].strip() for d in doc)


# ── doctrine ranking + coverage ──────────────────────────────────────────────

def test_rank_doctrine_puts_notes_first():
    doctrine = [
        {"unit_id": "u1", "text": "A raw verse with no label."},
        {"unit_id": "u2", "text": "Notes: the interpretive paragraph."},
        {"unit_id": "u3", "text": "Another verse."},
    ]
    ranked = MR.rank_doctrine(doctrine)
    assert ranked[0]["unit_id"] == "u2"  # the Notes unit leads


def test_koota_section_boundary_is_tagged_correctly(monkeypatch):
    """Fail-safe guard (S124 'never crop doctrine'): the whole koota-matching
    SECTION must be role=compatibility, and the adjacent marriage-MUHURTA units
    must NOT be -- so re-tagging can't silently crop koota content into the
    muhurta bucket (where a compatibility query would never load it)."""
    CR._reset_caches()
    tags = CR.load_merged_domain_tags()
    role = {u["unit_id"]: set(u.get("roles") or []) for u in tags["units"]}
    # inside the section -> compatibility (melapaka intro, a koota Note, varga koota)
    for uid in ("mc_p160_c1", "mc_p161_c2", "mc_p178_c0", "mc_p183_c1", "mc_p185_c0"):
        assert role.get(uid) == {"compatibility"}, f"{uid} should be compatibility"
    # just outside -> muhurta (8th-house-at-marriage, the 15 muhurtas)
    for uid in ("mc_p190_c0", "mc_p194_c1"):
        assert "compatibility" not in role.get(uid, set()), f"{uid} must not be compatibility"


def test_all_eight_koota_notes_survive_the_cap(monkeypatch):
    """The regression guard: every koota's actual Notes unit must reach the
    prompt. Name-matching dropped four (GrahaMaitri/Bhakoot don't even name
    their koota); Notes-first + whole-feed keeps all eight."""
    CR._reset_caches()
    doctrine = MR.collect_koota_doctrine()
    _, included = MR._build_user_prompt(
        {"kootas": [], "band": "Preferable", "mangal": {}}, doctrine)
    known_notes = ["mc_p161_c2", "mc_p165_c0", "mc_p166_c0", "mc_p167_c1",
                   "mc_p172_c0", "mc_p172_c1", "mc_p173_c1", "mc_p178_c0"]
    missing = [u for u in known_notes if u not in included]
    assert not missing, f"koota Notes dropped from the prompt: {missing}"


# ── llm_marriage_reading ─────────────────────────────────────────────────────

def test_negative_score_floors_to_zero():
    captured = {}
    facts = {"total_score": -2, "max_score": 36, "band": "x", "mangal": {},
             "kootas": [{"koota": "Varna", "label": "Varna", "covers": "c",
                         "score": -1, "max": 1, "level": "mindful"}]}

    def fake_llm(system, user, *, model, reasoning_effort):
        captured["user"] = user
        return "### Varna\nweak.\n### Overall\nok.", {}

    out = MR.llm_marriage_reading(facts, [{"unit_id": "u", "text": "Varna doctrine"}],
                                  llm=fake_llm)
    assert "-1" not in captured["user"] and "0 / 1" in captured["user"]
    assert "-2" not in captured["user"]  # total floored too
    varna = next(s for s in out["sections"] if s["title"] == "Varna")
    assert varna["score"] == 0


def test_reading_raises_without_doctrine():
    with pytest.raises(ValueError):
        MR.llm_marriage_reading(_facts(), [], llm=lambda *a, **k: ("x", {}))


def test_reading_feeds_real_scores_grounds_and_enriches():
    captured = {}

    def fake_llm(system, user, *, model, reasoning_effort):
        captured["system"] = system
        captured["user"] = user
        return ("### Varna (temperament & life outlook)\nYour outlooks line up well.\n"
                "### Nadi (health & progeny harmony)\nA genuine weak spot to face.\n"
                "### Overall\nAn honest, mixed picture."), {}

    doctrine = [{"unit_id": "mc_p161_c2", "text": "Notes: If the Varna of the bridegroom is higher..."}]
    out = MR.llm_marriage_reading(_facts(), doctrine, llm=fake_llm)

    titles = [s["title"] for s in out["sections"]]
    assert titles[0].startswith("Varna") and titles[-1] == "Overall"
    # the doctrine AND the real scores reach the prompt (no band abstraction)
    assert "Notes: If the Varna" in captured["user"]
    assert "1 / 1" in captured["user"]          # Varna score
    assert "0 / 8" in captured["user"]          # Nadi score
    assert "24.5 / 36" in captured["user"]      # overall total
    # no leftover persona / forced-politeness steering in the system prompt
    assert "friend" not in captured["system"].lower()
    assert "NON-FATALISTIC" not in captured["system"]
    assert "Plain, everyday English only" in captured["system"]
    # sections still enriched with the score for the inline UI pill
    varna = next(s for s in out["sections"] if s["title"].startswith("Varna"))
    assert varna["score"] == 1 and varna["max"] == 1
    overall = next(s for s in out["sections"] if s["title"] == "Overall")
    assert "score" not in overall


def test_reading_raises_on_unparseable_llm_output():
    doctrine = [{"unit_id": "mc_x", "text": "Nadi doctrine"}]
    with pytest.raises(ValueError):
        MR.llm_marriage_reading(_facts(), doctrine,
                                llm=lambda *a, **k: ("no headings here", {}))


# ── per-pairing richness + beyond mode ───────────────────────────────────────

def _facts_with_pairing():
    return {
        "total_score": 27.5, "max_score": 36, "band": "Preferable", "mangal": {},
        "kootas": [
            {"koota": "Vashya", "label": "Vashya (mutual influence)",
             "covers": "how naturally you sway and adapt to each other",
             "score": 1, "max": 2, "level": "partial",
             "pairing": {"boy": "Keeta", "girl": "Manava"}},
            {"koota": "Yoni", "label": "Yoni (physical & instinctive harmony)",
             "covers": "natural chemistry", "score": 1, "max": 4, "level": "partial",
             "pairing": {"boy": "Vyaghra", "girl": "Ashwa", "same": False}},
        ],
    }


def test_prompt_carries_the_specific_pairing_and_axis():
    captured = {}

    def fake_llm(system, user, *, model, reasoning_effort):
        captured["user"] = user
        return "### Vashya\nx\n### Yoni\ny\n### Overall\nz", {}

    MR.llm_marriage_reading(_facts_with_pairing(),
                            [{"unit_id": "u", "text": "koota doctrine"}], llm=fake_llm)
    u = captured["user"]
    # the plain-English glossed pairing is in the prompt (not just the score)
    assert "insect type (Keeta)" in u and "human type (Manava)" in u
    assert "Tiger (Vyaghra)" in u and "Horse (Ashwa)" in u
    # the koota's human axis is named so the model describes the right thing
    assert "instinctive temperament" in u
