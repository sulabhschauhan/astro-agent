"""S177 -- V1.1 "retire ChromaDB for palm": deterministic tagged-segment
retrieval. These tests pin the NEW default retrieval path and the index
builder. They import NOTHING that needs chromadb (palm_reading's `search` is a
lazy proxy as of S177), so they run in the lean/offline env.

Covers: (1) scripts/build_cheiro_feature_tags.py -- coverage, null fall-through,
determinism, pretty-print, registry parity; (2) the committed
data/cheiro_feature_tags.json is in sync with the builder; (3) the runtime
deterministic path -- shape parity with search(), page-scoping, score sentinel,
ordering, one-selection-per-feature, support-gate compatibility.

The ChromaDB revert path (flag off) stays pinned by test_palm_reading.py's
S81/S82 tests; this module is the ON (default) side.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

import agent.interpretive.palm_reading as pr
from agent.interpretive.feature_needles import RETRIEVAL_NEEDLES

_ROOT = Path(__file__).resolve().parents[2]
_SEARCH_KEYS = {
    "chunk_id", "text", "score", "book_name", "topic",
    "page_type", "language", "page_ref", "image_path",
}


def _load_builder():
    """Import scripts/build_cheiro_feature_tags.py by path (scripts/ is not a
    package)."""
    path = _ROOT / "scripts" / "build_cheiro_feature_tags.py"
    spec = importlib.util.spec_from_file_location("build_cheiro_feature_tags", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ─── Builder ──────────────────────────────────────────────────────────────

def test_builder_coverage_check_is_clean():
    b = _load_builder()
    assert b.verify_coverage(b.build_index()) == []


def test_builder_covers_every_registry_feature():
    b = _load_builder()
    feats = b.build_index()["features"]
    for feature in pr._FEATURE_REGISTRY:
        assert feature in feats, f"{feature!r} missing from the tag index"


def test_builder_null_range_is_honest_empty_with_reason():
    b = _load_builder()
    entry = b.build_index()["features"]["markings/other features"]
    assert entry["start"] is None and entry["end"] is None
    assert entry["chunk_ids"] == []
    assert entry.get("reason")  # the reason is carried over, not dropped


def test_builder_every_nonnull_feature_has_chunks():
    b = _load_builder()
    for key, entry in b.build_index()["features"].items():
        if entry.get("start") is None:
            continue
        assert entry["chunk_ids"], f"{key!r} resolved zero chunks"


def test_builder_known_doctrine_pages_present():
    b = _load_builder()
    corpus = {c["chunk_id"]: c for c in json.loads(
        (_ROOT / "data" / "cheiro" / "cheiro_clean_v1.json").read_text(encoding="utf-8"))}
    feats = b.build_index()["features"]

    def pages(feature):
        return {corpus[cid]["page_ref"] for cid in feats[feature]["chunk_ids"]}

    assert {162, 163, 164, 165} <= pages("fate line")
    assert {145, 155} <= pages("head line")
    assert {156, 159, 160} <= pages("heart line")  # p157-158 = documented gap


def test_builder_is_deterministic():
    b = _load_builder()
    assert b.build_index() == b.build_index()


def test_builder_all_mounts_share_the_111_113_block():
    b = _load_builder()
    feats = b.build_index()["features"]
    venus = feats["mount of venus"]["chunk_ids"]
    for m in ("mount of saturn", "mount of apollo", "mount of mercury",
              "mount of mars positive", "mount of mars negative", "mount of luna"):
        assert feats[m]["chunk_ids"] == venus, f"{m!r} should share the mounts block"


# ─── Committed index file is in sync + pretty-printed ───────────────────────

def test_committed_index_matches_builder():
    b = _load_builder()
    committed = json.loads(
        (_ROOT / "data" / "cheiro_feature_tags.json").read_text(encoding="utf-8"))
    assert committed["features"] == b.build_index()["features"], (
        "data/cheiro_feature_tags.json is stale -- rerun "
        "scripts/build_cheiro_feature_tags.py"
    )


def test_committed_index_is_pretty_printed():
    raw = (_ROOT / "data" / "cheiro_feature_tags.json").read_text(encoding="utf-8")
    # indent=2, not minified (S166 convention): newlines + 2-space indent present
    assert "\n" in raw
    assert '\n  "' in raw


# ─── Runtime: the deterministic selection path ──────────────────────────────

def test_default_is_deterministic(monkeypatch):
    monkeypatch.delenv("ASTRO_PALM_DETERMINISTIC", raising=False)
    monkeypatch.setattr(pr, "_PALM_DETERMINISTIC_RETRIEVAL", True)
    assert pr._deterministic_retrieval_enabled() is True


def test_env_forces_chromadb_revert(monkeypatch):
    monkeypatch.setenv("ASTRO_PALM_DETERMINISTIC", "0")
    assert pr._deterministic_retrieval_enabled() is False


def test_env_overrides_module_constant(monkeypatch):
    monkeypatch.setattr(pr, "_PALM_DETERMINISTIC_RETRIEVAL", False)
    monkeypatch.setenv("ASTRO_PALM_DETERMINISTIC", "1")
    assert pr._deterministic_retrieval_enabled() is True


def test_runtime_index_covers_registry():
    for feature in pr._FEATURE_REGISTRY:
        assert feature in pr._FEATURE_TAG_INDEX


def test_select_shape_matches_search_exactly():
    chunks, _ = pr._select_deterministic("life line")
    assert chunks, "life line must resolve chunks"
    for c in chunks:
        assert set(c.keys()) == _SEARCH_KEYS


def test_select_is_page_scoped_and_scored_sentinel():
    chunks, _ = pr._select_deterministic("life line")
    for c in chunks:
        assert 133 <= c["page_ref"] <= 139
        assert c["score"] == pr._DETERMINISTIC_SCORE == 1.0
        assert c["text"].strip()


def test_select_is_sorted_by_page_then_id():
    chunks, _ = pr._select_deterministic("head line")
    keys = [(c["page_ref"], c["chunk_id"]) for c in chunks]
    assert keys == sorted(keys)


def test_select_is_query_independent_and_idempotent():
    a, _ = pr._select_deterministic("fate line")
    b, _ = pr._select_deterministic("fate line")
    assert [c["chunk_id"] for c in a] == [c["chunk_id"] for c in b]


def test_select_empty_for_null_and_unknown():
    assert pr._select_deterministic("markings/other features")[0] == []
    assert pr._select_deterministic("no such feature")[0] == []


def test_full_candidates_empty_when_dogfood_off():
    # production (dogfood capture off): no near-miss log payload
    assert pr._DOGFOOD_CAPTURE is False
    _, fc = pr._select_deterministic("life line")
    assert fc == []


def test_selected_chunks_clear_the_support_gate():
    # The score sentinel (1.0) clears the floor so the NEEDLE check governs:
    # every life-line chunk naming its needle must be supported.
    needle = RETRIEVAL_NEEDLES["life line"][0]  # 'life'
    chunks, _ = pr._select_deterministic("life line")
    supported = [c for c in chunks if needle in c["text"].lower()]
    assert supported, "expected >=1 life-line chunk to name its needle"
    for c in supported:
        assert pr._chunk_supports_feature(c, "life line") is True


def test_every_nonnull_feature_keeps_a_gate_passing_chunk():
    # The reading-not-empty guarantee (S177): a page-scoped selection is only
    # useful if its chunks survive the support gate. For EVERY feature that has
    # any page-scoped chunks, at least one must pass _chunk_supports_feature --
    # otherwise that feature would silently read empty. Features with a null
    # page range (e.g. 'markings/other features') legitimately have zero chunks
    # and are exempt. Catches an index/needle drift that would empty a reading.
    emptied = []
    for feature in pr._FEATURE_REGISTRY:
        chunks, _ = pr._select_deterministic(feature)
        nonempty = [c for c in chunks if c.get("text", "").strip()]
        if not nonempty:
            continue  # null-range feature -> honest empty, exempt
        if not any(pr._chunk_supports_feature(c, feature) for c in nonempty):
            emptied.append(feature)
    assert not emptied, f"features whose page-scoped chunks all fail the gate: {emptied}"
