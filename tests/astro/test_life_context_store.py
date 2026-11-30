"""Per-chart life-context store tests (S172). Pure logic -- no LLM, no swisseph."""
from agent.astro import life_context_store as lcs


def test_round_trip(tmp_path):
    cid = "CANON0000000001"
    lcs.save(cid, {"marital_status": "married"}, cache_dir=str(tmp_path))
    assert lcs.load(cid, cache_dir=str(tmp_path)) == {"marital_status": "married"}


def test_save_merges_not_overwrites(tmp_path):
    cid = "CANON0000000001"
    lcs.save(cid, {"marital_status": "married"}, cache_dir=str(tmp_path))
    lcs.save(cid, {"current_place": "Dubai"}, cache_dir=str(tmp_path))
    assert lcs.load(cid, cache_dir=str(tmp_path)) == {
        "marital_status": "married", "current_place": "Dubai"}


def test_update_overwrites_same_field(tmp_path):
    cid = "CANON0000000001"
    lcs.save(cid, {"marital_status": "married"}, cache_dir=str(tmp_path))
    lcs.save(cid, {"marital_status": "unmarried"}, cache_dir=str(tmp_path))
    assert lcs.load(cid, cache_dir=str(tmp_path))["marital_status"] == "unmarried"


def test_missing_returns_empty(tmp_path):
    assert lcs.load("nope", cache_dir=str(tmp_path)) == {}


def test_empty_identity_and_empty_context_are_noops(tmp_path):
    lcs.save("", {"marital_status": "married"}, cache_dir=str(tmp_path))
    assert lcs.load("", cache_dir=str(tmp_path)) == {}
    lcs.save("CANON0000000001", {}, cache_dir=str(tmp_path))
    assert lcs.load("CANON0000000001", cache_dir=str(tmp_path)) == {}
