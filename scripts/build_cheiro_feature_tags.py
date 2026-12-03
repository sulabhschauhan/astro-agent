"""Build the deterministic Cheiro feature-tag index (S177).

V1.1 "RETIRE ChromaDB for palm" migration: this is the palm analog of the
astrology side's data/domain_tags_bphs.json -- a pure SELECTION index mapping
each palm feature to the Cheiro page-level chunk_ids that carry its doctrine,
derived DETERMINISTICALLY from the already-verified page ranges in
data/cheiro_feature_pages.json (S81/S82). No embeddings, no LLM, no ChromaDB:
feature -> every chunk whose page_ref falls in the feature's [start, end]
range (empty-text pages dropped). Reproducible byte-for-byte from source.

The chunk BODIES stay in data/cheiro/cheiro_clean_v1.json (the "units" file,
analogous to chapter_index_bphs.json); this index holds only chunk_ids, joined
at runtime by agent/interpretive/palm_reading.py.

S124 fail-safe: a feature with a null range (no verified chapter mapping, e.g.
"markings/other features") gets an explicit EMPTY selection + its reason,
never a guessed range. A non-null feature that resolves zero non-empty chunks
is a HARD build error (fail loud), not a silent empty.

Run:  python scripts/build_cheiro_feature_tags.py
Emits data/cheiro_feature_tags.json (pretty-printed, indent=2 -- S166).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_CORPUS_PATH = _ROOT / "data" / "cheiro" / "cheiro_clean_v1.json"
_RANGES_PATH = _ROOT / "data" / "cheiro_feature_pages.json"
_OUT_PATH = _ROOT / "data" / "cheiro_feature_tags.json"
_BOOK_NAME = "cheiroslanguageo00chei_1"

# Known doctrine pages that MUST survive selection -- a reconciliation guard
# (not a fit to events). Pages, not the old _c-suffixed chunk ids: our chunks
# are page-level (one chunk per page). From data/cheiro_feature_pages.json's
# own verified header.
_KNOWN_TARGET_PAGES: dict[str, list[int]] = {
    "fate line": [162, 163, 164, 165],
    "head line": [145, 155],
    "heart line": [156, 159, 160],  # p157-158 are the documented empty-chunk gap
}

# The mounts chapter in data/cheiro_feature_pages.json is a SINGLE 111-113 block
# that "covers all mounts" (its own verified comment); the ranges file only
# enumerates venus + jupiter explicitly. These additional palm_reading
# ._FEATURE_REGISTRY mount features share that SAME block -- SOURCED from the
# ranges file's own statement, not a guessed range, and strictly more faithful
# than the old path (which did an UNFILTERED whole-book search for them because
# _FEATURE_PAGE_RANGES.get(feature) was None). Mirrors _FEATURE_REGISTRY's
# mount entries; a test cross-checks the full set against the registry.
_ADDITIONAL_MOUNT_FEATURES: tuple[str, ...] = (
    "mount of saturn", "mount of apollo", "mount of mercury",
    "mount of mars positive", "mount of mars negative", "mount of luna",
)


def _load_corpus() -> list[dict]:
    try:
        data = json.loads(_CORPUS_PATH.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"FATAL: cannot read corpus {_CORPUS_PATH}: {exc}")
    if not isinstance(data, list) or not data:
        raise SystemExit(f"FATAL: corpus {_CORPUS_PATH} is not a non-empty list")
    return data


def _load_ranges() -> dict:
    try:
        return json.loads(_RANGES_PATH.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"FATAL: cannot read ranges {_RANGES_PATH}: {exc}")


def build_index() -> dict:
    """Pure function: returns the index dict. Deterministic given the two
    source files, so calling it twice yields identical output."""
    corpus = _load_corpus()
    ranges = _load_ranges()

    # page_ref -> chunk record (one chunk per page in this corpus).
    by_page: dict[int, dict] = {}
    for c in corpus:
        pg = c.get("page_ref")
        if isinstance(pg, int):
            by_page[pg] = c

    features: dict[str, dict] = {}
    for key, spec in ranges.items():
        if key.startswith("_"):  # e.g. "_comment"
            continue
        start, end = spec.get("start"), spec.get("end")
        entry: dict = {
            "start": start,
            "end": end,
            "source_chapter": spec.get("source_chapter"),
        }
        if start is None or end is None:
            # S124 fail-to-zero: honest empty selection, carry the reason.
            entry["reason"] = spec.get("reason")
            entry["chunk_ids"] = []
            features[key] = entry
            continue
        chunk_ids = [
            by_page[pg]["chunk_id"]
            for pg in range(start, end + 1)
            if pg in by_page and (by_page[pg].get("text") or "").strip()
        ]
        entry["chunk_ids"] = chunk_ids
        features[key] = entry

    # Extend the single mounts block (111-113) to the remaining registry mount
    # features absent from the ranges file (see _ADDITIONAL_MOUNT_FEATURES).
    mount_block = features.get("mount of venus")
    if mount_block is not None and mount_block.get("start") is not None:
        for key in _ADDITIONAL_MOUNT_FEATURES:
            if key in features:
                continue
            features[key] = {
                "start": mount_block["start"],
                "end": mount_block["end"],
                "source_chapter": "THE MOUNTS (shared 111-113 block, all mounts)",
                "chunk_ids": list(mount_block["chunk_ids"]),
            }

    return {
        "_comment": (
            "S177 deterministic palm retrieval index (V1.1 'retire ChromaDB for "
            "palm'). Palm analog of data/domain_tags_bphs.json. Each feature maps "
            "to the cheiro_clean_v1.json chunk_ids whose page_ref falls in its "
            "verified [start,end] range (empty-text pages dropped). Selection "
            "only -- chunk bodies live in data/cheiro/cheiro_clean_v1.json, "
            "joined at runtime by agent/interpretive/palm_reading.py. Regenerate "
            "with scripts/build_cheiro_feature_tags.py; never hand-edit. "
            "A null range = honest empty (no guessed range), S124 fail-safe."
        ),
        "_provenance": {
            "source_corpus": "data/cheiro/cheiro_clean_v1.json",
            "source_ranges": "data/cheiro_feature_pages.json",
            "book_name": _BOOK_NAME,
        },
        "features": features,
    }


def verify_coverage(index: dict) -> list[str]:
    """Returns a list of coverage problems (empty == all good). Fails loud:
    (1) every NON-NULL-range feature must resolve >= 1 chunk (else a filter
    silently dropped real doctrine); (2) the known doctrine pages must survive."""
    problems: list[str] = []
    corpus = {c["chunk_id"]: c for c in _load_corpus()}
    feats = index["features"]

    for key, entry in feats.items():
        start, end = entry.get("start"), entry.get("end")
        if start is None or end is None:
            if entry.get("chunk_ids"):
                problems.append(f"{key!r}: null range but non-empty selection")
            continue
        if not entry.get("chunk_ids"):
            problems.append(
                f"{key!r}: verified range {start}-{end} resolved ZERO non-empty "
                f"chunks (a filter is silently dropping doctrine)"
            )
        # every selected chunk_id must exist in the corpus and be in range
        for cid in entry["chunk_ids"]:
            rec = corpus.get(cid)
            if rec is None:
                problems.append(f"{key!r}: chunk_id {cid} not in corpus")
            elif not (start <= rec.get("page_ref", -1) <= end):
                problems.append(f"{key!r}: chunk_id {cid} out of range {start}-{end}")

    # known-page reconciliation guard
    for key, pages in _KNOWN_TARGET_PAGES.items():
        selected_pages = {
            corpus[cid]["page_ref"] for cid in feats[key]["chunk_ids"] if cid in corpus
        }
        for pg in pages:
            if pg not in selected_pages:
                problems.append(
                    f"{key!r}: known doctrine page {pg} missing from selection"
                )
    return problems


def main() -> int:
    index = build_index()
    problems = verify_coverage(index)
    if problems:
        print("COVERAGE CHECK FAILED:", file=sys.stderr)
        for p in problems:
            print("  -", p, file=sys.stderr)
        return 1
    _OUT_PATH.write_text(
        json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    feats = index["features"]
    print(f"Wrote {_OUT_PATH.relative_to(_ROOT)} ({len(feats)} features)")
    for key, entry in feats.items():
        n = len(entry["chunk_ids"])
        tag = "" if entry.get("start") is not None else "  [null range -> honest empty]"
        print(f"  {key:28s} {n:2d} chunks  (pages {entry.get('start')}-{entry.get('end')}){tag}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
