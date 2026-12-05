#!/usr/bin/env python3
"""Read-only CUG tester review: joins accounts.sqlite with telemetry.sqlite.

Usage:
    python scripts/cug_review.py [--name SUBSTR] [--accounts PATH] [--telemetry PATH]

Both DBs are opened read-only (mode=ro); nothing is ever written.
Default paths: newest YYYYMMDD subdir of data/_cug_snapshots/, else data/.
"""
import argparse
import os
import sqlite3
import sys
from collections import defaultdict

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SNAP_DIR = os.path.join(REPO_ROOT, "data", "_cug_snapshots")
SEP = "=" * 78
SUB = "-" * 78


def resolve_default_paths():
    """Return (accounts, telemetry) defaults, resolved from the repo root."""
    try:
        if os.path.isdir(SNAP_DIR):
            subs = sorted(
                d for d in os.listdir(SNAP_DIR)
                if os.path.isdir(os.path.join(SNAP_DIR, d))
            )
            if subs:
                latest = os.path.join(SNAP_DIR, subs[-1])
                return (os.path.join(latest, "accounts.sqlite"),
                        os.path.join(latest, "telemetry.sqlite"))
    except OSError as exc:
        print(f"note: could not scan {SNAP_DIR}: {exc}", file=sys.stderr)
    return (os.path.join(REPO_ROOT, "data", "accounts.sqlite"),
            os.path.join(REPO_ROOT, "data", "telemetry.sqlite"))


def open_ro(path):
    if not os.path.isfile(path):
        print(f"ERROR: database file not found: {path}", file=sys.stderr)
        sys.exit(2)
    try:
        uri = "file:" + path.replace("\\", "/").replace("?", "%3f").replace("#", "%23") + "?mode=ro"
        return sqlite3.connect(uri, uri=True)
    except sqlite3.Error as exc:
        print(f"ERROR: cannot open {path} read-only: {exc}", file=sys.stderr)
        sys.exit(2)


def fetch(conn, table, label):
    """Fetch all rows of a table as dicts; missing table -> [] with a note."""
    try:
        cur = conn.execute(f"SELECT * FROM {table}")
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]
    except sqlite3.OperationalError as exc:
        print(f"note: {label}.{table} unavailable ({exc}); treated as empty")
        return []


def trunc(text, n=100):
    t = (text or "").replace("\n", " ").strip()
    return t if len(t) <= n else t[: n - 1] + "…"


def fmt(v):
    return "-" if v is None else str(v)


def money(v):
    return "-" if v is None else f"{float(v):.4f}"


def print_questions(events, indent="  "):
    for e in events:
        print(f"{indent}{fmt(e.get('ts'))} | {fmt(e.get('outcome'))} | "
              f"{fmt(e.get('model'))} | ${money(e.get('cost_usd'))} | "
              f"rating={fmt(e.get('rating'))}")
        q = e.get("question") or ""
        print(f"{indent}  Q: {trunc(q)}")
        if len(q.replace("\n", " ").strip()) > 100:
            print(f"{indent}     full: {q}")


def main():
    ap = argparse.ArgumentParser(
        description="Read-only review of CUG tester activity (accounts + telemetry).")
    ap.add_argument("--name", help="case-insensitive substring filter on profile name")
    ap.add_argument("--accounts", help="path to accounts.sqlite")
    ap.add_argument("--telemetry", help="path to telemetry.sqlite")
    args = ap.parse_args()

    d_acc, d_tel = resolve_default_paths()
    acc_path = os.path.abspath(args.accounts) if args.accounts else d_acc
    tel_path = os.path.abspath(args.telemetry) if args.telemetry else d_tel
    print(f"accounts : {acc_path}")
    print(f"telemetry: {tel_path}")

    acc = open_ro(acc_path)
    tel = open_ro(tel_path)

    try:
        users = {r["user_id"]: r for r in fetch(acc, "users", "accounts")}
        profiles = {r["user_id"]: r for r in fetch(acc, "user_profile", "accounts")}
        credits = {r["user_id"]: r for r in fetch(acc, "credits", "accounts")}
        charts = defaultdict(list)
        for r in fetch(acc, "user_charts", "accounts"):
            charts[r["user_id"]].append(r)
        ledger = defaultdict(list)
        for r in fetch(acc, "credit_ledger", "accounts"):
            ledger[r["user_id"]].append(r)
        events_all = fetch(tel, "events", "telemetry")
    finally:
        acc.close()
        tel.close()

    events = defaultdict(list)
    for e in events_all:
        events[e.get("user_id")].append(e)
    for lst in events.values():
        lst.sort(key=lambda e: (e.get("ts") or "", e.get("id") or 0))

    needle = args.name.lower() if args.name else None
    shown = 0
    for uid, u in sorted(users.items(), key=lambda kv: str(kv[1].get("created_at"))):
        p = profiles.get(uid)
        pname = (p or {}).get("name")
        if needle and needle not in (pname or "").lower():
            continue
        shown += 1
        print("\n" + SEP)
        print(f"{pname or '(no profile name)'}  | user_id={uid} | "
              f"auth_kind={fmt(u.get('auth_kind'))} | created_at={fmt(u.get('created_at'))}"
              f" | status={fmt(u.get('status'))}")
        print(SEP)
        if p:
            print(f"Birth: dob={fmt(p.get('dob'))} tob={fmt(p.get('tob'))} "
                  f"place={fmt(p.get('place'))} "
                  f"time_confident={fmt(p.get('birth_time_confident'))}")
        else:
            print("Birth: (no profile)")
        c = credits.get(uid)
        if c:
            g, used = c.get("granted_credits") or 0, c.get("used_credits") or 0
            print(f"Credits: granted={g} used={used} remaining={g - used}")
        else:
            print("Credits: (no credits row)")
        cl = charts.get(uid, [])
        print(f"Charts claimed: {len(cl)}")
        for ch in cl:
            lab = f" ({ch['label']})" if ch.get("label") else ""
            print(f"  - {ch.get('chart_id')}{lab}")

        evs = events.get(uid, [])
        qa = [e for e in evs if e.get("event") == "qa_turn"]
        print(SUB)
        print(f"qa_turn events: {len(qa)}  (ts | outcome | model | cost_usd | rating)")
        print_questions(qa)
        print(SUB)
        print("Other events: " + ", ".join(
            f"{k}={sum(1 for e in evs if e.get('event') == k)}"
            for k in ("palm_reading", "error", "feedback")))
        led_sum = sum(float(r.get("real_cost_usd") or 0) for r in ledger.get(uid, []))
        tel_sum = sum(float(e.get("cost_usd") or 0) for e in evs)
        print(f"Cost cross-check: ledger real_cost_usd sum=${led_sum:.4f} "
              f"({len(ledger.get(uid, []))} rows) vs telemetry cost_usd sum=${tel_sum:.4f}")

    if shown == 0:
        print("\n(no testers matched)")

    # Unattributed / anonymous
    print("\n" + SEP)
    print("UNATTRIBUTED / ANONYMOUS (user_id NULL or not in users table)")
    print(SEP)
    any_un = False
    for uid in sorted(events, key=lambda k: (k is not None, str(k))):
        if uid is not None and uid in users:
            continue
        any_un = True
        evs = events[uid]
        counts = defaultdict(int)
        for e in evs:
            counts[e.get("event")] += 1
        label = "None (no user_id)" if uid is None else f"{uid} (not in users)"
        print(f"\n[{label}]  " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items(), key=lambda kv: str(kv[0]))))
        qa = [e for e in evs if e.get("event") == "qa_turn"]
        for e in qa:
            print(f"  {fmt(e.get('ts'))} | {fmt(e.get('outcome'))} | {trunc(e.get('question'))}")
    if not any_un:
        print("(none)")


if __name__ == "__main__":
    main()
