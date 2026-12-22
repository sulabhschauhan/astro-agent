"""Accounts + credits store (S176). SQLite, separate DB file from telemetry.

Implements the ratified LOGIN_DESIGN_S174 account model -- user_id (random
surrogate) owns chart_ids; provider-held identity (OIDC `sub`). S180: the
Google email/name/picture/locale are now ALSO retained (owner-approved,
disclosed in the privacy page) -- PLUS the S176 credits layer:

  * Every user gets a ONE-TIME free grant of FREE_GRANT_CREDITS credits.
  * 1 credit = USD_PER_CREDIT of REAL OpenAI cost, so the free grant caps real
    spend at FREE_GRANT_CREDITS * USD_PER_CREDIT = $1.00 per user.
  * Credits are the USER-FACING unit (honest abstract unit, no dollar claim --
    S176 decision). The dollar cap is internal metering only.
  * credit_ledger is the per-user usage log ("how much of the free tier used").

Design locks honoured:
  * SEPARATE accounts.sqlite from telemetry.sqlite (LOGIN_DESIGN §8.11).
  * chart_id is NOT ownable by re-entry -- claim = charts you created (§8.8).
  * Birth data is never stored here; only the chart_id hash.

Concurrency: connection-per-call, WAL + busy_timeout (same pattern as the
telemetry sink). `charge` is a single atomic transaction. The gate-then-charge
check can let a user overshoot by at most one question under concurrency -- an
accepted pilot trade-off, documented, not a locking bug.
"""
from __future__ import annotations

import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

# ---- Credit economics (S176) -------------------------------------------------
FREE_GRANT_CREDITS = 10.0          # one-time free grant, shown to the user
USD_PER_CREDIT = 0.10              # 1 credit = $0.10 REAL cost -> grant caps at $1.00
FREE_CAP_USD = round(FREE_GRANT_CREDITS * USD_PER_CREDIT, 6)

_DB_ENV = "ASTRO_ACCOUNTS_DB"
_DEFAULT_DB = Path(__file__).resolve().parents[2] / "data" / "accounts.sqlite"


def _db_path() -> str:
    return os.environ.get(_DB_ENV) or str(_DEFAULT_DB)


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _connect() -> sqlite3.Connection:
    path = _db_path()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  user_id    TEXT PRIMARY KEY,
  created_at TEXT NOT NULL,
  status     TEXT NOT NULL,          -- active | disabled | deleted
  auth_kind  TEXT NOT NULL           -- 'google' | 'dev'
) STRICT;

CREATE TABLE IF NOT EXISTS user_identifiers (
  user_id   TEXT NOT NULL REFERENCES users(user_id),
  provider  TEXT NOT NULL,           -- 'google' | 'dev'
  subject   TEXT NOT NULL,           -- OIDC `sub` (opaque, provider-held; NOT an email)
  created_at TEXT NOT NULL,
  email          TEXT,               -- S180: Google account email (retained, disclosed)
  email_verified INTEGER,
  display_name   TEXT,
  picture_url    TEXT,
  locale         TEXT,
  updated_at     TEXT,
  PRIMARY KEY (provider, subject)
) STRICT;

CREATE TABLE IF NOT EXISTS credits (
  user_id         TEXT PRIMARY KEY REFERENCES users(user_id),
  granted_credits REAL NOT NULL,
  used_credits    REAL NOT NULL DEFAULT 0,
  granted_at      TEXT NOT NULL
) STRICT;

CREATE TABLE IF NOT EXISTS credit_ledger (
  id                INTEGER PRIMARY KEY,
  user_id           TEXT NOT NULL REFERENCES users(user_id),
  ts                TEXT NOT NULL,
  run_id            TEXT,
  kind              TEXT NOT NULL,   -- 'ask' (billable) etc.
  model             TEXT,
  real_cost_usd     REAL NOT NULL,
  credits_charged   REAL NOT NULL,
  prompt_tokens     INTEGER,
  completion_tokens INTEGER
) STRICT;
CREATE INDEX IF NOT EXISTS ledger_user ON credit_ledger(user_id);

CREATE TABLE IF NOT EXISTS user_charts (
  user_id    TEXT NOT NULL REFERENCES users(user_id),
  chart_id   TEXT NOT NULL,
  label      TEXT,
  claimed_at TEXT NOT NULL,
  PRIMARY KEY (user_id, chart_id)
) STRICT;

-- The user's OWN birth details, for pre-filling the form on return (S176).
-- This is birth PII stored server-side (a deliberate convenience reversal of
-- "store only the hash"); it lives ONLY here, in the gitignored accounts DB,
-- and is the single place a user's birth data persists under their account.
CREATE TABLE IF NOT EXISTS user_profile (
  user_id              TEXT PRIMARY KEY REFERENCES users(user_id),
  name                 TEXT,
  dob                  TEXT,
  tob                  TEXT,
  place                TEXT,
  birth_time_confident INTEGER NOT NULL DEFAULT 0,
  updated_at           TEXT NOT NULL
) STRICT;
"""


_IDENTITY_COLS = (("email", "TEXT"), ("email_verified", "INTEGER"),
                  ("display_name", "TEXT"), ("picture_url", "TEXT"),
                  ("locale", "TEXT"), ("updated_at", "TEXT"))


_PROFILE_COLS = (("gender", "TEXT"),)


def _ensure_schema(conn) -> None:
    """Create tables if absent, then additively + idempotently add any missing
    identity columns (S180) so pre-existing DBs upgrade with no data loss."""
    conn.executescript(_SCHEMA)
    have = {r["name"] for r in conn.execute("PRAGMA table_info(user_identifiers)")}
    for col, typ in _IDENTITY_COLS:
        if col not in have:
            conn.execute(f"ALTER TABLE user_identifiers ADD COLUMN {col} {typ}")
    have_p = {r["name"] for r in conn.execute("PRAGMA table_info(user_profile)")}
    for col, typ in _PROFILE_COLS:
        if col not in have_p:
            conn.execute(f"ALTER TABLE user_profile ADD COLUMN {col} {typ}")
    conn.commit()


def init_db() -> None:
    """Create tables if absent. Safe to call on every startup."""
    conn = _connect()
    try:
        _ensure_schema(conn)
        conn.commit()
    finally:
        conn.close()


def get_or_create_user(provider: str, subject: str, auth_kind: str | None = None,
                       *, email: str | None = None,
                       email_verified: bool | None = None,
                       display_name: str | None = None,
                       picture_url: str | None = None,
                       locale: str | None = None) -> str:
    """Resolve (provider, subject) to a user_id, creating the account + its
    one-time free credit grant on first sight. Idempotent: the same subject
    always returns the same user_id and NEVER re-grants credits.

    S180: optional Google profile fields are stored on create and REFRESHED on
    each later login (a claim that is missing keeps the stored value)."""
    auth_kind = auth_kind or provider
    ev = None if email_verified is None else int(bool(email_verified))
    conn = _connect()
    try:
        _ensure_schema(conn)
        row = conn.execute(
            "SELECT user_id FROM user_identifiers WHERE provider=? AND subject=?",
            (provider, subject),
        ).fetchone()
        if row:
            with conn:
                conn.execute(
                    "UPDATE user_identifiers SET "
                    "email=COALESCE(?,email), email_verified=COALESCE(?,email_verified), "
                    "display_name=COALESCE(?,display_name), "
                    "picture_url=COALESCE(?,picture_url), locale=COALESCE(?,locale), "
                    "updated_at=? WHERE provider=? AND subject=?",
                    (email, ev, display_name, picture_url, locale, _utc(),
                     provider, subject),
                )
            return row["user_id"]
        user_id = uuid.uuid4().hex
        now = _utc()
        with conn:  # one transaction for the whole account creation
            conn.execute(
                "INSERT INTO users(user_id, created_at, status, auth_kind) "
                "VALUES(?,?,?,?)",
                (user_id, now, "active", auth_kind),
            )
            conn.execute(
                "INSERT INTO user_identifiers(user_id, provider, subject, created_at, "
                "email, email_verified, display_name, picture_url, locale, updated_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?)",
                (user_id, provider, subject, now, email, ev, display_name,
                 picture_url, locale, now),
            )
            conn.execute(
                "INSERT INTO credits(user_id, granted_credits, used_credits, granted_at) "
                "VALUES(?,?,?,?)",
                (user_id, FREE_GRANT_CREDITS, 0.0, now),
            )
        return user_id
    finally:
        conn.close()


def get_identity(user_id: str) -> dict:
    """Stored Google identity for a user (email, display_name, ...); {} if none."""
    conn = _connect()
    try:
        _ensure_schema(conn)
        row = conn.execute(
            "SELECT email, email_verified, display_name, picture_url, locale "
            "FROM user_identifiers WHERE user_id=? ORDER BY created_at LIMIT 1",
            (user_id,),
        ).fetchone()
        if not row:
            return {}
        d = dict(row)
        if d.get("email_verified") is not None:
            d["email_verified"] = bool(d["email_verified"])
        return d
    finally:
        conn.close()


def get_balance(user_id: str) -> dict:
    """Credit balance for a user. Raises nothing for an unknown user -- returns
    a zeroed-but-granted view so callers get a stable shape."""
    conn = _connect()
    try:
        conn.executescript(_SCHEMA)
        row = conn.execute(
            "SELECT granted_credits, used_credits FROM credits WHERE user_id=?",
            (user_id,),
        ).fetchone()
        granted = float(row["granted_credits"]) if row else 0.0
        used = float(row["used_credits"]) if row else 0.0
        remaining = max(round(granted - used, 6), 0.0)
        return {
            "granted_credits": round(granted, 4),
            "used_credits": round(used, 4),
            "remaining_credits": round(remaining, 4),
            "real_cost_usd_used": round(used * USD_PER_CREDIT, 6),
            "free_cap_usd": FREE_CAP_USD,
            "usd_per_credit": USD_PER_CREDIT,
        }
    finally:
        conn.close()


def user_exists(user_id: str) -> bool:
    """True iff `user_id` is a real account row.

    A session cookie whose user_id has NO row is a GHOST -- e.g. the accounts DB
    was recreated after the cookie was issued (a redeploy before the persistent
    volume existed, S177). The credit gate must treat a ghost as "log in again"
    (401), NEVER "out of credits" (402): a missing user has no `credits` row, so
    get_balance reports remaining=0, which is INDISTINGUISHABLE from a genuinely
    exhausted account without this existence check. See auth.current_user (S193)."""
    if not user_id:
        return False
    conn = _connect()
    try:
        conn.executescript(_SCHEMA)
        return conn.execute(
            "SELECT 1 FROM users WHERE user_id=?", (user_id,)
        ).fetchone() is not None
    finally:
        conn.close()


def has_credits(user_id: str, min_remaining: float = 0.0) -> bool:
    """True iff the user has strictly more than `min_remaining` credits left.
    Gate BEFORE an answer; the actual cost is charged AFTER (post-hoc token
    usage), so a user may overshoot the cap by at most one question."""
    return get_balance(user_id)["remaining_credits"] > min_remaining


def charge(
    user_id: str,
    real_cost_usd: float,
    *,
    run_id: str | None = None,
    model: str | None = None,
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
    kind: str = "ask",
) -> dict:
    """Deduct the credit-equivalent of a REAL dollar cost and append a ledger
    row (the per-user usage log). Returns the fresh balance. One atomic
    transaction. A non-positive cost still logs a zero-charge ledger row so the
    usage history is complete."""
    credits_charged = round(max(real_cost_usd or 0.0, 0.0) / USD_PER_CREDIT, 6)
    conn = _connect()
    try:
        conn.executescript(_SCHEMA)
        with conn:
            conn.execute(
                "UPDATE credits SET used_credits = used_credits + ? WHERE user_id=?",
                (credits_charged, user_id),
            )
            conn.execute(
                "INSERT INTO credit_ledger(user_id, ts, run_id, kind, model, "
                "real_cost_usd, credits_charged, prompt_tokens, completion_tokens) "
                "VALUES(?,?,?,?,?,?,?,?,?)",
                (user_id, _utc(), run_id, kind, model,
                 round(real_cost_usd or 0.0, 6), credits_charged,
                 prompt_tokens, completion_tokens),
            )
        return get_balance(user_id)
    finally:
        conn.close()


def claim_chart(user_id: str, chart_id: str, label: str | None = None) -> None:
    """Record that a user created/consulted a chart (claim = created, never by
    re-entry -- §8.8). No-op if already claimed."""
    if not (user_id and chart_id):
        return
    conn = _connect()
    try:
        conn.executescript(_SCHEMA)
        with conn:
            conn.execute(
                "INSERT OR IGNORE INTO user_charts(user_id, chart_id, label, claimed_at) "
                "VALUES(?,?,?,?)",
                (user_id, chart_id, label, _utc()),
            )
    finally:
        conn.close()


def save_profile(user_id: str, name: str | None, dob: str | None, tob: str | None,
                 place: str | None, birth_time_confident: bool = False,
                 gender: str | None = None) -> None:
    """Store/overwrite the user's own birth details (pre-fill convenience).
    No-op without a user_id. Fail-open at the call site."""
    if not user_id:
        return
    conn = _connect()
    try:
        _ensure_schema(conn)
        with conn:
            conn.execute(
                "INSERT INTO user_profile(user_id, name, dob, tob, place, "
                "birth_time_confident, gender, updated_at) VALUES(?,?,?,?,?,?,?,?) "
                "ON CONFLICT(user_id) DO UPDATE SET name=excluded.name, "
                "dob=excluded.dob, tob=excluded.tob, place=excluded.place, "
                "birth_time_confident=excluded.birth_time_confident, "
                "gender=excluded.gender, "
                "updated_at=excluded.updated_at",
                (user_id, name, dob, tob, place,
                 1 if birth_time_confident else 0, gender, _utc()),
            )
    finally:
        conn.close()


def get_profile(user_id: str) -> dict | None:
    """The user's saved birth details as a BirthDetails-shaped dict, or None."""
    if not user_id:
        return None
    conn = _connect()
    try:
        _ensure_schema(conn)
        row = conn.execute(
            "SELECT name, dob, tob, place, birth_time_confident, gender "
            "FROM user_profile WHERE user_id=?", (user_id,)).fetchone()
        if not row:
            return None
        return {
            "name": row["name"] or "",
            "dob": row["dob"] or "",
            "tob": row["tob"] or "",
            "place": row["place"] or "",
            "birth_time_confident": bool(row["birth_time_confident"]),
            "gender": row["gender"] or "",
        }
    finally:
        conn.close()


def usage_log(user_id: str, limit: int = 50) -> list[dict]:
    """Recent billable events for a user, newest first (account/usage page)."""
    conn = _connect()
    try:
        conn.executescript(_SCHEMA)
        rows = conn.execute(
            "SELECT ts, run_id, kind, model, real_cost_usd, credits_charged, "
            "prompt_tokens, completion_tokens FROM credit_ledger "
            "WHERE user_id=? ORDER BY id DESC LIMIT ?",
            (user_id, int(limit)),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
