"""Replay a logged web Q&A answer BY REFERENCE (no stored text blob).

Reads the qa_content row for --run-id (segment_ids, unit_ids, payload_hash,
corpus_version), re-selects those ids from the version-controlled corpus
(data/chapter_index_bphs.json) using payload_builder's own loaders/splitters,
recomputes the corpus payload hash + current corpus_version and prints VERIFIED
or MISMATCH. The hash covers corpus text only (kept segments + whole-chapter
units); the fact block is NOT reconstructible here (see payload_json
fact_block_sha256).

Usage: python -I scripts/replay_qa.py --run-id RUN [--db PATH] [--full]
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent.astro import payload_builder as pb  # noqa: E402
from agent.astro import trace_log  # noqa: E402


def rebuild(segment_ids, unit_ids):
    """Return (segments, units) payload-shaped dicts rebuilt from the corpus."""
    all_units = pb._load_chapter_index()
    tags = pb._short_tag_map(all_units)
    by_id = {u["unit_id"]: u for u in all_units}
    seg_by_id, whole = {}, {}
    for uid in unit_ids:
        u = by_id.get(uid)
        if u is None:
            continue
        clean = pb.strip_devanagari(u["text"])
        raw = pb.split_unit_segments(clean)
        if len(raw) <= 1:
            whole[uid] = {"unit_id": uid, "text": clean}
            continue
        for i, (_n, t, _o) in enumerate(raw):
            sid = f"{tags[uid]}_s{i + 1:03d}"
            seg_by_id[sid] = {"segment_id": sid, "text": t,
                              "text_sha256": pb.sha256_text(t), "kept": True}
    segs = [seg_by_id[s] for s in segment_ids if s in seg_by_id]
    missing = [s for s in segment_ids if s not in seg_by_id]
    units = [whole[u] for u in unit_ids if u in whole]
    return segs, units, missing


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--db", default=None)
    ap.add_argument("--full", action="store_true", help="print full texts")
    a = ap.parse_args(argv)
    db = Path(a.db) if a.db else trace_log._sqlite_path()
    if not db.exists():
        print(f"ERROR: db not found: {db}")
        return 2
    conn = sqlite3.connect(str(db))
    try:
        row = conn.execute("SELECT segment_ids, unit_ids, payload_hash, "
                           "corpus_version, question FROM qa_content WHERE run_id=?",
                           (a.run_id,)).fetchone()
    except sqlite3.OperationalError as e:
        print(f"ERROR: qa_content unreadable/old schema: {e}")
        return 2
    finally:
        conn.close()
    if row is None:
        print(f"ERROR: no qa_content row for run_id={a.run_id}")
        return 2
    seg_json, unit_json, stored_hash, stored_ver, question = row
    if seg_json is None and unit_json is None:
        print("ERROR: row predates reference capture (no segment_ids/unit_ids)")
        return 2
    seg_ids = json.loads(seg_json or "[]")
    unit_ids = json.loads(unit_json or "[]")
    segs, units, missing = rebuild(seg_ids, unit_ids)
    new_hash = trace_log.corpus_payload_hash(segs, units)
    new_ver = trace_log.corpus_version()
    print(f"question: {question}")
    print(f"segments: {len(seg_ids)} ({len(segs)} rebuilt, {len(missing)} missing); "
          f"whole-chapter units rebuilt: {len(units)} of {len(unit_ids)} selected units")
    for s in segs:
        print(f"--- {s['segment_id']} ({len(s['text'])} chars)")
        print(s["text"] if a.full else s["text"][:200].replace("\n", " "))
    for u in units:
        print(f"--- UNIT {u['unit_id']} ({len(u['text'])} chars)")
        print(u["text"] if a.full else u["text"][:200].replace("\n", " "))
    ver_ok = stored_ver == new_ver
    hash_ok = stored_hash == new_hash and not missing
    print(f"corpus_version: stored={stored_ver} current={new_ver} -> "
          f"{'VERIFIED' if ver_ok else 'MISMATCH'}")
    print(f"payload_hash:   stored={stored_hash} recomputed={new_hash} -> "
          f"{'VERIFIED' if hash_ok else 'MISMATCH'}")
    return 0 if (ver_ok and hash_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
