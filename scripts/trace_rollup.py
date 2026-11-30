"""Phase-1 rollup over the structured trace sink (S171).

Reads diagnostics/trace/*.jsonl (the PII-free records trace_log.py writes, one per
answer) and prints a Markdown health summary across N runs. This is the "in one go,
see what's going wrong" layer: routing distribution, the under-tagging signal,
over-budget / refusal rates, cost, and the caught-miss trend -- the questions we
otherwise reconstruct by hand from one capture at a time.

READ-ONLY. Touches no live code path. Imports only stdlib. Fail-soft per line: a
malformed record is skipped and counted, never fatal.

    python scripts/trace_rollup.py                     # all of diagnostics/trace/
    python scripts/trace_rollup.py --days 7            # last 7 UTC days
    python scripts/trace_rollup.py path/to/file.jsonl  # specific file(s)

Python 3.11.
"""
from __future__ import annotations

import argparse
import datetime
import glob
import json
import os
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

_REPO_ROOT = Path(__file__).resolve().parents[1]
_TRACE_DIR = _REPO_ROOT / "diagnostics" / "trace"


def iter_records(paths: Iterable[str]) -> tuple[list[dict], int]:
    """Load JSONL records from the given files. Returns (records, bad_line_count).
    A line that is not valid JSON is skipped, not fatal."""
    records: list[dict] = []
    bad = 0
    for p in paths:
        try:
            with open(p, encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                        if isinstance(rec, dict):
                            records.append(rec)
                        else:
                            bad += 1
                    except (ValueError, TypeError):
                        bad += 1
        except OSError:
            continue
    return records, bad


def iter_records_sqlite(db_path: str, since: str | None = None) -> tuple[list[dict], int]:
    """Load records from the S174 SQLite telemetry sink. Reads the `payload`
    column (the exact dict trace_log wrote), so aggregate()/render() are identical
    to the JSONL path -- that identity is the Phase-A parity guarantee. `since` is
    an ISO ts lower bound (WHERE ts >= ?). Returns (records, bad_row_count);
    a payload that is not a JSON object is skipped and counted, never fatal."""
    import sqlite3
    records: list[dict] = []
    bad = 0
    try:
        conn = sqlite3.connect(db_path)
    except sqlite3.Error:
        return records, bad
    try:
        if since:
            cur = conn.execute("SELECT payload FROM events WHERE ts >= ? ORDER BY id", (since,))
        else:
            cur = conn.execute("SELECT payload FROM events ORDER BY id")
        for (payload,) in cur:
            try:
                rec = json.loads(payload)
            except (ValueError, TypeError):
                bad += 1
                continue
            if isinstance(rec, dict):
                records.append(rec)
            else:
                bad += 1
    except sqlite3.Error:
        pass
    finally:
        conn.close()
    return records, bad


def _pct(n: int, d: int) -> float:
    return round(100.0 * n / d, 1) if d else 0.0


def _num(x: Any) -> float | None:
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _dedup_latest_feedback(feedback: list[dict]) -> dict:
    """Latest rating per run_id (ISO ts lexicographic compare). S172: feedback is
    append-only, so last-write-wins is applied HERE, in the rollup."""
    latest: dict[str, tuple[str, str]] = {}
    for r in feedback:
        rid = r.get("run_id")
        if not rid:
            continue
        ts = r.get("ts") or ""
        if rid not in latest or ts >= latest[rid][0]:
            latest[rid] = (ts, r.get("rating"))
    return {rid: rt for rid, (ts, rt) in latest.items()}


def _feedback_summary(feedback_rows: list[dict], qa_rows: list[dict], n_runs: int) -> dict:
    """Up/down counts over the deduped latest rating per run_id, plus a 👎-by-outcome
    join (the improvement signal: which kinds of answer draw thumbs-down)."""
    latest = _dedup_latest_feedback(feedback_rows)
    up = sum(1 for rt in latest.values() if rt == "up")
    down = sum(1 for rt in latest.values() if rt == "down")
    run_outcome = {r.get("run_id"): r.get("outcome") for r in qa_rows if r.get("run_id")}
    down_by_outcome = Counter(
        run_outcome.get(rid, "unknown") for rid, rt in latest.items() if rt == "down")
    return {
        "rated": len(latest),
        "up": up,
        "down": down,
        "up_pct_of_rated": _pct(up, len(latest)),
        "rated_pct_of_runs": _pct(len(latest), n_runs),
        "down_by_outcome": down_by_outcome.most_common(),
    }


def aggregate(records: list[dict]) -> dict:
    """Compute the rollup. Every field is defensive: missing keys count as absent,
    never raise. S172: records are partitioned by `event`; the answer metrics
    below compute over qa_turn rows ONLY, so feedback/palm/error rows never skew a
    denominator."""
    _all = records
    by_event: Counter = Counter((r.get("event") or "qa_turn") for r in _all)
    records = [r for r in _all if (r.get("event") or "qa_turn") == "qa_turn"]
    feedback_rows = [r for r in _all if r.get("event") == "feedback"]
    palm = [r for r in _all if r.get("event") == "palm_reading"]
    errors = [r for r in _all if r.get("event") == "error"]
    n = len(records)
    refused = sum(1 for r in records if r.get("refused"))
    gate_refused = sum(1 for r in records if r.get("gate_refused_outright"))
    interp_refused = sum(1 for r in records if r.get("interpreter_refused"))
    over_budget = sum(1 for r in records if r.get("over_budget"))
    fanout = sum(1 for r in records if r.get("fanout_triggered"))
    ghosts = sum(1 for r in records if (r.get("ghost_citations") or []))

    # Routing: which domains the gate-approved plan actually used.
    domain_counter: Counter = Counter()
    for r in records:
        pag = r.get("plan_after_gate") or {}
        for d in (pag.get("domains") or []):
            domain_counter[d] += 1

    # Over-inclusion signal: fail-safe-untagged share of kept segments. A high share
    # means segments ride the fail-safe (kept though untagged, not earning their place
    # by a domain match) -- the corpus is under-tagged in a way that adds NOISE.
    # NOTE: this does NOT catch the opposite failure -- a relevant unit never SELECTED
    # because its domain wasn't tagged (this session's planetary_nature miss). That
    # omission leaves no segment in any counter here; detecting it needs an
    # expected-unit-coverage signal, not built.
    df_match = df_failsafe = df_unknown = df_dropped = df_yoga = 0
    for r in records:
        # The payload-level domain_filter nests its tallies under "counts"
        # (planner.filter_segments_by_domain): {"planned_domains", "counts": {...}, "segment_cut_pct", ...}.
        df = (r.get("domain_filter") or {}).get("counts") or {}
        df_match += int(df.get("kept_domain_match") or 0)
        df_failsafe += int(df.get("kept_failsafe_untagged") or 0)
        df_unknown += int(df.get("kept_failsafe_unknown_id") or 0)
        df_dropped += int(df.get("dropped_domain_miss") or 0)
        df_yoga += int(df.get("kept_yoga_tag") or 0)
    kept_total = df_match + df_failsafe + df_unknown + df_yoga

    # Cost + size by model.
    by_model: dict[str, dict] = {}
    for r in records:
        m = r.get("model") or "unknown"
        u = r.get("usage") or {}
        slot = by_model.setdefault(m, {"runs": 0, "prompt_tokens": 0.0,
                                        "cost_usd": 0.0, "cost_known": 0})
        slot["runs"] += 1
        pt = _num(u.get("prompt_tokens"))
        if pt is not None:
            slot["prompt_tokens"] += pt
        c = _num(u.get("cost_usd"))
        if c is not None:
            slot["cost_usd"] += c
            slot["cost_known"] += 1

    # Timings: mean seconds per stage.
    stage_tot: dict[str, float] = {}
    stage_cnt: Counter = Counter()
    for r in records:
        for stage, sec in (r.get("timings") or {}).items():
            v = _num(sec)
            if v is not None:
                stage_tot[stage] = stage_tot.get(stage, 0.0) + v
                stage_cnt[stage] += 1
    stage_mean = {s: round(stage_tot[s] / stage_cnt[s], 3) for s in stage_tot}

    # caught-miss (verifiability) trend.
    cmr = [_num(r.get("caught_miss_rate_pct")) for r in records]
    cmr = [x for x in cmr if x is not None]

    return {
        "total_records": len(_all),
        "by_event": dict(by_event),
        "outcome_distribution": Counter(
            r.get("outcome") for r in records if r.get("outcome")).most_common(),
        "feedback": _feedback_summary(feedback_rows, records, n),
        "errors": {
            "count": len(errors),
            "top_error_types": Counter(
                r.get("error_type") or "unknown" for r in errors).most_common(10),
        },
        "palm": {
            "count": len(palm),
            "validation_passed": sum(1 for r in palm if r.get("validation_passed") is True),
            "validation_failed": sum(1 for r in palm if r.get("validation_passed") is False),
        },
        "runs": n,
        "refused_pct": _pct(refused, n),
        "gate_refused_pct": _pct(gate_refused, n),
        "interpreter_refused_pct": _pct(interp_refused, n),
        "over_budget_pct": _pct(over_budget, n),
        "fanout_pct": _pct(fanout, n),
        "ghost_citation_runs": ghosts,
        "top_domains": domain_counter.most_common(15),
        "segment_sourcing": {
            "kept_domain_match": df_match,
            "kept_failsafe_untagged": df_failsafe,
            "kept_failsafe_unknown_id": df_unknown,
            "kept_yoga_tag": df_yoga,
            "dropped_domain_miss": df_dropped,
            "failsafe_untagged_pct_of_kept": _pct(df_failsafe, kept_total),
        },
        "by_model": by_model,
        "stage_mean_seconds": stage_mean,
        "caught_miss_rate_pct": {
            "mean": round(sum(cmr) / len(cmr), 2) if cmr else None,
            "n": len(cmr),
        },
    }


def render(summary: dict, bad_lines: int = 0) -> str:
    s = summary
    out = [f"# Trace rollup — {s['runs']} answer runs "
           f"({s.get('total_records', s['runs'])} total records)"]
    ev = s.get("by_event") or {}
    if ev:
        out.append("events: " + ", ".join(f"{k}={v}" for k, v in sorted(ev.items())))
    if bad_lines:
        out.append(f"_(skipped {bad_lines} malformed line(s))_")
    out += [
        "",
        "## Outcomes",
        f"- refused: {s['refused_pct']}%  (gate {s['gate_refused_pct']}%, "
        f"interpreter {s['interpreter_refused_pct']}%)",
        f"- over budget: {s['over_budget_pct']}%   fan-out: {s['fanout_pct']}%   "
        f"ghost-citation runs: {s['ghost_citation_runs']}",
    ]
    out += ["", "## Outcome distribution"]
    out += [f"- {o}: {c}" for o, c in s.get("outcome_distribution", [])] or ["- (none)"]
    fb = s.get("feedback") or {}
    out += [
        "",
        "## Feedback",
        f"- rated: {fb.get('rated', 0)} ({fb.get('rated_pct_of_runs', 0)}% of runs)   "
        f"up: {fb.get('up', 0)}   down: {fb.get('down', 0)}   "
        f"up rate: {fb.get('up_pct_of_rated', 0)}% of rated",
    ]
    if fb.get("down_by_outcome"):
        out.append("- thumbs-down by outcome: "
                   + ", ".join(f"{o}={c}" for o, c in fb["down_by_outcome"]))
    err = s.get("errors") or {}
    out += ["", f"## Errors: {err.get('count', 0)}"]
    out += [f"- {t}: {c}" for t, c in err.get("top_error_types", [])]
    pl = s.get("palm") or {}
    out += ["", f"## Palm readings: {pl.get('count', 0)} "
            f"(validation passed {pl.get('validation_passed', 0)}, "
            f"failed {pl.get('validation_failed', 0)})"]
    out += [
        "",
        "## Routing (gate-approved domains)",
    ]
    out += [f"- {d}: {c}" for d, c in s["top_domains"]] or ["- (none)"]
    seg = s["segment_sourcing"]
    out += [
        "",
        "## Segment sourcing (under-tagging signal)",
        f"- domain-match: {seg['kept_domain_match']}   "
        f"fail-safe-untagged: {seg['kept_failsafe_untagged']}   "
        f"unknown-id: {seg['kept_failsafe_unknown_id']}   "
        f"dropped(off-domain): {seg['dropped_domain_miss']}",
        f"- **fail-safe-untagged = {seg['failsafe_untagged_pct_of_kept']}% of kept** "
        "(high => under-tagged/noisy; does NOT catch a relevant unit never selected)",
        "",
        "## Cost & size by model",
    ]
    for m, v in sorted(s["by_model"].items()):
        runs = v["runs"] or 1
        out.append(
            f"- {m}: {v['runs']} runs, avg prompt {round(v['prompt_tokens'] / runs):,} tok, "
            f"total cost ${round(v['cost_usd'], 4)} (known on {v['cost_known']})")
    out += ["", "## Mean seconds per stage"]
    out += [f"- {st}: {sec}" for st, sec in sorted(s["stage_mean_seconds"].items())] or ["- (none)"]
    cm = s["caught_miss_rate_pct"]
    out += ["", f"## Caught-miss rate: mean {cm['mean']} (n={cm['n']})"]
    return "\n".join(out)


def _default_paths(days: int | None) -> list[str]:
    files = sorted(glob.glob(str(_TRACE_DIR / "*.jsonl")))
    if days is None:
        return files
    cutoff = datetime.datetime.now(datetime.timezone.utc).date() - datetime.timedelta(days=days - 1)
    kept = []
    for f in files:
        stem = os.path.basename(f)[:-6]  # strip .jsonl
        try:
            d = datetime.date.fromisoformat(stem)
        except ValueError:
            kept.append(f)  # non-dated name: keep, let the reader decide
            continue
        if d >= cutoff:
            kept.append(f)
    return kept


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Roll up the structured trace sink.")
    ap.add_argument("paths", nargs="*", help="JSONL files (default: diagnostics/trace/*.jsonl)")
    ap.add_argument("--days", type=int, default=None, help="only the last N UTC days")
    ap.add_argument("--sqlite", metavar="DB", default=None,
                    help="read the S174 SQLite telemetry sink instead of JSONL")
    ap.add_argument("--since", default=None,
                    help="with --sqlite: ISO ts lower bound (WHERE ts >= ...)")
    args = ap.parse_args(argv)
    if args.sqlite:
        records, bad = iter_records_sqlite(args.sqlite, args.since)
        print(render(aggregate(records), bad))
        return
    paths = args.paths or _default_paths(args.days)
    if not paths:
        print(f"# Trace rollup — no files under {_TRACE_DIR}")
        return
    records, bad = iter_records(paths)
    print(render(aggregate(records), bad))


if __name__ == "__main__":
    main()
