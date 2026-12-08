"""Tests for the S182 Phase 2 content-ROLE axis + book-agnostic loader.

Covers corpus_registry (the book registry + merged, role-stamped loaders) and
the planner role gate (select_units / filter_segments_by_domain /
derive_query_roles). No LLM, no network -- pure on-disk corpus.

THE LOAD-BEARING GUARANTEE this file pins: MC is a permanent active book, but a
reading query (roles=["reading"]) still selects BPHS only, because MC carries no
`reading` role -- so every existing natal answer is unchanged. MC content enters
selection ONLY when the query's roles ask for compatibility/muhurta. The single
global kill-switch (ASTRO_CORPUS_MINIMAL) drops to the BPHS-only baseline.
"""
import json
import os

import pytest

from agent.astro import corpus_registry as CR
from agent.astro import planner as P


@pytest.fixture(autouse=True)
def _clean_corpus_env(monkeypatch):
    """Each test starts with the full (MC-active) corpus and a cleared cache,
    and leaves no state."""
    monkeypatch.delenv(CR.CORPUS_MINIMAL_FLAG, raising=False)
    CR._reset_caches()
    yield
    CR._reset_caches()


def _mc_on(monkeypatch):
    """MC is active by default now; just ensure the kill-switch is off."""
    monkeypatch.delenv(CR.CORPUS_MINIMAL_FLAG, raising=False)
    CR._reset_caches()


def _minimal(monkeypatch):
    """Engage the global kill-switch -> BPHS-only baseline."""
    monkeypatch.setenv(CR.CORPUS_MINIMAL_FLAG, "1")
    CR._reset_caches()


def _plan(domains, caps=None):
    return P.Plan(question="q", domains=list(domains), houses=[7],
                  whose_chart="self", time_scope="none", in_scope=True,
                  reasoning="r", capabilities=list(caps or []))


# ── registry ────────────────────────────────────────────────────────────────

def test_both_books_active_by_default():
    assert CR.registered_book_ids() == ("bphs", "mc")


def test_minimal_flag_drops_to_bphs_only(monkeypatch):
    _minimal(monkeypatch)
    assert CR.registered_book_ids() == ("bphs",)


def test_kill_switch_invalidates_merged_cache(monkeypatch):
    full = len(CR.load_merged_chapter_index())
    _minimal(monkeypatch)
    minimal = len(CR.load_merged_chapter_index())
    assert full > minimal  # the kill-switch drops MC units


# ── merged loaders + role stamping ───────────────────────────────────────────

def test_minimal_flag_is_bphs_only_all_reading(monkeypatch):
    _minimal(monkeypatch)
    tags = CR.load_merged_domain_tags()
    assert tags["books"] == ["bphs"]
    assert tags["segments"], "expected BPHS segments"
    assert all(s["roles"] == ["reading"] for s in tags["segments"])
    assert all(s["book_id"] == "bphs" for s in tags["segments"])


def test_merged_tags_on_carries_mc_roles(monkeypatch):
    _mc_on(monkeypatch)
    tags = CR.load_merged_domain_tags()
    assert tags["books"] == ["bphs", "mc"]
    mc_segs = [s for s in tags["segments"] if s["book_id"] == "mc"]
    assert mc_segs, "MC segments expected when flag on"
    roles_seen = {tuple(s["roles"]) for s in mc_segs}
    # MC segments are single-role compatibility or muhurta (per the stamp script)
    assert roles_seen <= {("compatibility",), ("muhurta",)}
    # the Varna koota Note unit is compatibility
    varna = next(u for u in tags["units"] if u["unit_id"] == "mc_p161_c2")
    assert varna["roles"] == ["compatibility"]


def test_no_id_collision_between_books(monkeypatch):
    _mc_on(monkeypatch)
    tags = CR.load_merged_domain_tags()
    ids = [s["segment_id"] for s in tags["segments"]]
    assert len(ids) == len(set(ids)), "segment ids collide across books"
    uids = [u["unit_id"] for u in CR.load_merged_chapter_index()]
    assert len(uids) == len(set(uids)), "unit ids collide across books"


def test_unknown_book_default_roles_fail_safe():
    # A frozen book dataclass with no stored roles -> default_roles applied.
    assert CR.MC.default_roles == ("compatibility", "muhurta")
    assert CR.BPHS.default_roles == ("reading",)


# ── role vocabulary / gating ─────────────────────────────────────────────────

def test_strip_gated_roles_removes_remedy_and_prashna():
    assert CR.strip_gated_roles(
        ["reading", "remedy", "prashna", "compatibility", "muhurta"]
    ) == ["reading", "compatibility", "muhurta"]


def test_derive_query_roles_reading_default():
    assert P.derive_query_roles(_plan(["marriage"])) == ["reading"]


def test_derive_query_roles_adds_muhurta_on_capability():
    assert P.derive_query_roles(_plan(["travel"], caps=["muhurta"])) == \
        ["muhurta", "reading"]


def test_resolve_roles_override_always_unions_reading():
    assert P._resolve_roles(_plan(["marriage"]), ["compatibility"]) == \
        ["compatibility", "reading"]
    # OFF roles stripped even from an explicit override
    assert P._resolve_roles(_plan(["marriage"]), ["remedy"]) == ["reading"]


# ── select_units role gate ───────────────────────────────────────────────────

def test_reading_query_has_no_mc_units():
    # MC is active, but a reading-only plan (default roles) gates it out.
    sel = P.select_units(_plan(["marriage"]))
    assert not any(u.startswith("mc_") for u in sel.unit_ids)


def test_select_units_reading_only_is_byte_identical(monkeypatch):
    _minimal(monkeypatch)
    minimal = set(P.select_units(_plan(["marriage"])).unit_ids)
    _mc_on(monkeypatch)
    full = set(P.select_units(_plan(["marriage"]), roles=["reading"]).unit_ids)
    assert full == minimal, "reading-only selection changed when MC was active"


def test_select_units_compatibility_pulls_mc_marriage_units(monkeypatch):
    _mc_on(monkeypatch)
    reading = set(P.select_units(_plan(["marriage"]), roles=["reading"]).unit_ids)
    compat = set(P.select_units(_plan(["marriage"]),
                                roles=["reading", "compatibility"]).unit_ids)
    added = compat - reading
    assert added, "compatibility role added no MC units"
    assert all(u.startswith("mc_") for u in added)
    assert "mc_p161_c2" in added  # the Varna koota Note unit


def test_select_units_muhurta_pulls_mc_muhurta_units(monkeypatch):
    _mc_on(monkeypatch)
    sel = P.select_units(_plan(["travel"], caps=["muhurta"]),
                         roles=["reading", "muhurta"])
    mc = [u for u in sel.unit_ids if u.startswith("mc_")]
    assert mc, "muhurta role pulled in no MC units for a travel-muhurta query"


# ── filter_segments_by_domain role gate (stub, like test_yoga_augment) ───────

class _RolePlan:
    domains = ["marriage"]
    roles = ["reading", "compatibility"]


def _role_tags_stub(seg_roles):
    return lambda *a, **k: {
        "segments": [{"segment_id": sid, "domains": ["marriage"], "roles": roles}
                     for sid, roles in seg_roles.items()],
        "units": [],
    }


def test_filter_drops_segment_whose_role_misses_query(monkeypatch):
    monkeypatch.setattr(P, "_load_domain_tags",
                        _role_tags_stub({"mc_x_s001": ["muhurta"]}))
    payload = {"segments": [{"segment_id": "mc_x_s001", "tokens": 5, "kept": True}]}
    out = P.filter_segments_by_domain(payload, _RolePlan())
    seg = out["segments"][0]
    assert seg["kept"] is False
    assert seg["domain_filter"] == "dropped_role_miss"
    assert out["domain_filter"]["counts"]["dropped_role_miss"] == 1


def test_filter_keeps_segment_whose_role_matches_query(monkeypatch):
    monkeypatch.setattr(P, "_load_domain_tags",
                        _role_tags_stub({"mc_x_s001": ["compatibility"]}))
    payload = {"segments": [{"segment_id": "mc_x_s001", "tokens": 5, "kept": True}]}
    out = P.filter_segments_by_domain(payload, _RolePlan())
    assert out["segments"][0]["kept"] is True
    assert out["domain_filter"]["query_roles"] == ["compatibility", "reading"]


# ── end-to-end: koota Notes reachable in a compatibility payload ─────────────

def _chart():
    hdr = json.load(open(
        os.path.join(CR.REPO_ROOT, "data", "career_payload_bphs.json"),
        encoding="utf-8"))["header"]
    return {"lord_house_map": hdr["lord_house_map"],
            "ascendant_sign": hdr.get("ascendant_sign")}


def test_koota_notes_reachable_in_compat_payload_absent_in_reading(monkeypatch):
    _mc_on(monkeypatch)
    plan = _plan(["marriage"])
    chart = _chart()
    koota_units = ["mc_p161_c2", "mc_p165_c0", "mc_p166_c0", "mc_p167_c1",
                   "mc_p172_c0", "mc_p172_c1", "mc_p173_c1", "mc_p178_c0"]

    compat = P.build_from_plan(plan, chart, roles=["reading", "compatibility"])
    compat_units = {u["unit_id"] for u in compat["payload"]["units"]}
    assert all(k in compat_units for k in koota_units), "a koota Note unit is missing"
    assert not compat["refused"]
    assert compat["tokens"] < P.HARD_CONTEXT_CEILING  # no budget needed, caveat holds

    reading = P.build_from_plan(plan, chart, roles=["reading"])
    reading_units = {u["unit_id"] for u in reading["payload"]["units"]}
    assert not any(u.startswith("mc_") for u in reading_units), \
        "a reading query loaded MC content"
