"""Structured pipeline trace sink (S171 Phase 0).

ONE JSONL line per answered question -> diagnostics/trace/<YYYY-MM-DD>.jsonl.
The queryable counterpart to qa_capture.py's human-readable Markdown: same event,
same single call site (frontend/app.py), but a flat, PII-FREE structural record
that a Phase-1 rollup can aggregate across runs.

WHAT THIS IS / IS NOT
- IS: the per-stage routing/selection/cost/outcome telemetry already assembled on
  result["trace"], rendered as data -- not recomputed. Join key: run_id, also
  stamped into the qa_capture Markdown header for the same turn.
- IS NOT: a second copy of any stage logic. This module imports NOTHING from
  agent.astro (the qa_capture imports-nothing rule / KNOWN_PATTERNS P-030): a
  drifting second computation is exactly the defect we avoid. It only reads keys
  off the result dict the pipeline already returns.

PRIVACY (the reason this is separate from qa_capture): stores NO birth details,
NO chart_facts, NO fact-block text, NO verse/corpus text. Two caveats, stated
honestly rather than labelled "PII-free":
  - `chart_id` is a truncated sha256 of the birth identity -- a PSEUDONYMOUS
    grouping key, NOT anonymisation (the birth-detail space is enumerable, so a
    plain hash is reversible by brute force). Salt/HMAC it if unlinkability is
    ever required.
  - `question` is the user's OWN query text and may itself contain personal
    details ("...before my move to Dubai in March"). It is the one free-text
    field to hash or scrub first if this stream is ever retained long-term,
    shipped off the box, or opened to Phase-2 user-level logging.
qa_capture keeps the full, PII-bearing, gitignored Markdown.

FAIL-OPEN: every path swallows its own errors at WARNING. Telemetry must never
cost the user an answer (same posture as qa_capture).

Python 3.11.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import logging
import os
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

__all__ = ["TRACE_LOG_VERSION", "enabled", "log_trace", "log_error", "log_feedback",
           "log_palm_reading"]

TRACE_LOG_VERSION = "trace-log-1.0"

_REPO_ROOT = Path(__file__).resolve().parents[2]
_TRACE_DIR = _REPO_ROOT / "diagnostics" / "trace"

# Set ASTRO_TRACE_LOG=0 to turn it off. ON by default (same posture as qa_capture).
_DISABLED_VALUES = {"0", "false", "no", "off"}

# S174 Phase A -- SQLite telemetry sink. The per-write open("a") JSONL append is
# not concurrency-safe across processes on Windows; SQLite (WAL + busy_timeout)
# serialises writers. ASTRO_TRACE_BACKEND selects the sink(s):
#   "jsonl"  -- the original append-only JSONL only (pre-S174 behaviour)
#   "sqlite" -- the SQLite DB only
#   "both"   -- DEFAULT: write JSONL (the established source of truth) AND SQLite
#               in parallel, for the migration soak (Phase A). The SQLite write is
#               fail-open and isolated, so it can NEVER break the JSONL write or
#               the answer. Row-for-row parity between the two is what Phase B
#               verifies before the JSONL cut-over.
_BACKENDS = {"jsonl", "sqlite", "both"}
_DEFAULT_BACKEND = "both"


def enabled() -> bool:
    return os.environ.get("ASTRO_TRACE_LOG", "1").strip().lower() not in _DISABLED_VALUES


def _backend() -> str:
    b = os.environ.get("ASTRO_TRACE_BACKEND", _DEFAULT_BACKEND).strip().lower()
    return b if b in _BACKENDS else _DEFAULT_BACKEND


def _sqlite_path() -> Path:
    """The telemetry DB path. ASTRO_TRACE_SQLITE_PATH overrides it (tests point it
    at a tmp dir; a deployment may relocate it). Default: data/telemetry.sqlite
    (gitignored with its -wal/-shm sidecars)."""
    override = os.environ.get("ASTRO_TRACE_SQLITE_PATH")
    return Path(override) if override else _REPO_ROOT / "data" / "telemetry.sqlite"


def _chart_id(chart_facts: Optional[dict]) -> Optional[str]:
    """A stable, PII-free handle for one chart: a truncated sha256 of its birth
    identity. Source values are hashed, NEVER stored. Returns None if no stable
    identity is present."""
    if not isinstance(chart_facts, dict):
        return None
    ident: Any = None
    bd = chart_facts.get("birth_details")
    meta = chart_facts.get("meta")
    if isinstance(bd, dict) and bd:
        ident = bd
    elif isinstance(meta, dict) and meta.get("local_datetime"):
        ident = {"ldt": meta.get("local_datetime"), "asc": chart_facts.get("ascendant_sign")}
    elif chart_facts.get("ascendant_sign"):
        ident = {"asc": chart_facts.get("ascendant_sign")}
    if ident is None:
        return None
    try:
        blob = json.dumps(ident, sort_keys=True, default=str, ensure_ascii=False)
    except (TypeError, ValueError):
        return None
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def _plan_fields(obj: Any) -> Optional[dict]:
    if obj is None:
        return None
    return {
        "domains": list(getattr(obj, "domains", None) or []),
        "houses": list(getattr(obj, "houses", None) or []),
        "time_scope": getattr(obj, "time_scope", None),
        "whose_chart": getattr(obj, "whose_chart", None),
        "capabilities": list(getattr(obj, "capabilities", None) or []),
    }


def _outcome(result: dict, trace: dict) -> str:
    """Single terminal-disposition label for the turn (S172), earliest-stage-first.
    Ghost citations are a SEPARATE quality flag (ghost_citations), NOT an outcome
    -- an answer with a ghost is still an answer."""
    if trace.get("gate_refused_outright"):
        return "GATE_REFUSED"
    if trace.get("over_budget") and result.get("refused"):
        return "OVER_BUDGET"
    if trace.get("interpreter_refused"):
        return "INTERP_REFUSED"
    if result.get("refused"):
        return "REFUSED"
    if result.get("declined"):
        return "DECLINED"
    return "OK"


def _record(run_id: str, question: str, result: dict,
            chart_facts: Optional[dict], *,
            chart_id: Optional[str] = None, event: str = "qa_turn",
            user_id: Optional[str] = None,
            versions: Optional[dict] = None) -> dict:
    """The PII-free structural subset. Missing keys -> None/0; never raises."""
    result = result or {}
    trace = result.get("trace") or {}
    payload = trace.get("payload") or {}
    segments = payload.get("segments") or []
    kept = result.get("kept_claims") or []
    dropped = result.get("dropped_claims") or []
    verif = result.get("verifiability") if isinstance(result.get("verifiability"), dict) else {}
    usage = result.get("usage") or {}
    fanout = trace.get("fanout") or {}
    return {
        "trace_log_version": TRACE_LOG_VERSION,
        "event": event,
        "run_id": run_id,
        "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "chart_id": chart_id if chart_id is not None else _chart_id(chart_facts),
        "question": question,                       # user's own query; free text, may contain PII (see docstring)
        "pipeline_version": result.get("pipeline_version"),
        "schema_version": (versions or {}).get("schema_version"),
        "git_sha": (versions or {}).get("git_sha"),
        "outcome": _outcome(result, trace),
        "user_id": user_id,
        "plan_before_gate": trace.get("plan_before_gate"),
        "plan_after_gate": _plan_fields(result.get("plan")),
        "gate_refused_outright": trace.get("gate_refused_outright"),
        "declined": result.get("declined"),
        "dropped_domains": result.get("dropped_domains"),
        "refused": bool(result.get("refused")),
        "refused_at": trace.get("refused_at"),
        "unit_ids": trace.get("unit_ids"),
        "per_domain_units": trace.get("per_domain_units"),
        "segments_total": len(segments),
        "segments_kept": len([s for s in segments if s.get("kept")]),
        "whole_units": len(payload.get("units") or []),
        "domain_filter": payload.get("domain_filter"),
        "approx_tokens": result.get("tokens"),
        "estimated_real_tokens": trace.get("estimated_real_tokens"),
        "over_budget": trace.get("over_budget"),
        "corpus_fraction": trace.get("corpus_fraction"),
        "model": result.get("model"),
        "usage": {"prompt_tokens": usage.get("prompt_tokens"),
                  "completion_tokens": usage.get("completion_tokens"),
                  "cost_usd": usage.get("cost_usd") or usage.get("cost")},
        "interpreter_refused": trace.get("interpreter_refused"),
        "ghost_citations": result.get("ghost_citations"),
        "claims_kept": len(kept),
        "claims_dropped": len(dropped),
        "silent_on_count": len(result.get("silent_on") or []),
        "caught_miss_rate_pct": verif.get("caught_miss_rate_pct"),
        "fanout_triggered": bool(fanout.get("triggered")),
        "timings": trace.get("timings") or {},
    }


def _append_jsonl(rec: dict) -> Path:
    """Append one JSONL record to today's trace file. May raise -- callers wrap
    it so telemetry never breaks the turn (S172)."""
    _TRACE_DIR.mkdir(parents=True, exist_ok=True)
    day = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    path = _TRACE_DIR / f"{day}.jsonl"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
    return path


# Promoted, indexable columns. `payload` always holds the EXACT dict _append_jsonl
# would serialise, so the rollup reads json.loads(payload) and aggregate() is
# byte-identical to the JSONL path -- the promoted columns are redundant
# projections for indexing/retention only (S174 design doc §3.2).
_EVENTS_DDL = """
CREATE TABLE IF NOT EXISTS events(
  id             INTEGER PRIMARY KEY,
  run_id         TEXT,
  ts             TEXT,
  event          TEXT,
  outcome        TEXT,
  chart_id       TEXT,
  user_id        TEXT,
  schema_version INTEGER,
  model          TEXT,
  cost_usd       REAL,
  question       TEXT,
  rating         TEXT,
  payload        TEXT NOT NULL
){strict}
"""
_EVENTS_INDEXES = (
    "CREATE INDEX IF NOT EXISTS events_run ON events(run_id)",
    "CREATE INDEX IF NOT EXISTS events_ts ON events(ts)",
    "CREATE INDEX IF NOT EXISTS events_chart ON events(chart_id)",
    "CREATE INDEX IF NOT EXISTS events_user ON events(user_id)",
)


def _as_text(v: Any) -> Optional[str]:
    return None if v is None else str(v)


def _as_int(v: Any) -> Optional[int]:
    if isinstance(v, bool) or v is None:
        return None
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _as_real(v: Any) -> Optional[float]:
    if isinstance(v, bool) or v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _promoted_columns(rec: dict) -> dict:
    """Pull the indexable columns out of the record, coerced to their declared
    SQL types (None on any mismatch) so a STRICT insert can never fail on type --
    the authoritative copy is always `payload`."""
    usage = rec.get("usage") if isinstance(rec.get("usage"), dict) else {}
    return {
        "run_id": _as_text(rec.get("run_id")),
        "ts": _as_text(rec.get("ts")),
        "event": _as_text(rec.get("event")) or "qa_turn",
        "outcome": _as_text(rec.get("outcome")),
        "chart_id": _as_text(rec.get("chart_id")),
        "user_id": _as_text(rec.get("user_id")),
        "schema_version": _as_int(rec.get("schema_version")),
        "model": _as_text(rec.get("model")),
        "cost_usd": _as_real((usage or {}).get("cost_usd") or (usage or {}).get("cost")),
        "question": _as_text(rec.get("question")),
        "rating": _as_text(rec.get("rating")),
    }


def _strict_suffix(sqlite3_mod) -> str:
    """STRICT tables need SQLite >= 3.37. Degrade gracefully on older builds."""
    try:
        parts = tuple(int(x) for x in sqlite3_mod.sqlite_version.split("."))
        return " STRICT" if parts >= (3, 37, 0) else ""
    except (ValueError, AttributeError):
        return ""


def _append_sqlite(rec: dict) -> Path:
    """Insert one event row into the SQLite sink (WAL, busy_timeout). One
    connection per call -- Streamlit reruns are short and SQLite's own lock
    serialises concurrent writers. May raise; the caller isolates it so a SQLite
    failure never touches the JSONL write or the answer."""
    import sqlite3
    path = _sqlite_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = _promoted_columns(rec)
    payload = json.dumps(rec, ensure_ascii=False, default=str)
    conn = sqlite3.connect(str(path), timeout=5.0)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute(_EVENTS_DDL.format(strict=_strict_suffix(sqlite3)))
        for stmt in _EVENTS_INDEXES:
            conn.execute(stmt)
        conn.execute(
            "INSERT INTO events(run_id, ts, event, outcome, chart_id, user_id, "
            "schema_version, model, cost_usd, question, rating, payload) "
            "VALUES(:run_id, :ts, :event, :outcome, :chart_id, :user_id, "
            ":schema_version, :model, :cost_usd, :question, :rating, :payload)",
            {**cols, "payload": payload},
        )
        conn.commit()
    finally:
        conn.close()
    return path


def _append(rec: dict) -> Optional[Path]:
    """Shared write path for every log_* function (S172). Dispatches to the
    backend(s) ASTRO_TRACE_BACKEND selects. The JSONL write keeps its original
    behaviour (exceptions propagate to the caller's wrapper, exactly as pre-S174);
    the SQLite write is isolated and fail-open so it can never break JSONL or the
    answer. Returns a path when at least one sink wrote."""
    backend = _backend()
    path: Optional[Path] = None
    if backend in ("jsonl", "both"):
        path = _append_jsonl(rec)
    if backend in ("sqlite", "both"):
        try:
            sqlite_path = _append_sqlite(rec)
            path = path or sqlite_path
        except Exception as e:  # noqa: BLE001 -- the SQLite sink must never break JSONL or the answer
            logger.warning("trace_log SQLite sink failed: %s: %s", type(e).__name__, e)
    return path


def log_trace(run_id: str, question: str, result: dict,
              chart_facts: Optional[dict] = None, *,
              chart_id: Optional[str] = None,
              user_id: Optional[str] = None,
              versions: Optional[dict] = None) -> Optional[Path]:
    """Append one structural JSONL line for this answer. Never raises.

    chart_id (S172): the CANONICAL chart identity -- the same value the caller
    uses as the fact-cache key (fact_store.chart_identity_key). When supplied it
    is written verbatim; trace_log does NOT re-derive identity (P-030: one
    identity, one owner). The in-module _chart_id(chart_facts) survives ONLY as a
    fallback for a caller that cannot supply it (e.g. an early crash before the
    key is computed)."""
    try:
        if not enabled():
            return None
        rec = _record(run_id, question, result, chart_facts, chart_id=chart_id,
                      user_id=user_id, versions=versions)
        return _append(rec)
    except Exception as e:  # noqa: BLE001 -- telemetry must never break an answer
        logger.warning("trace_log.log_trace failed: %s: %s", type(e).__name__, e)
        return None


def log_error(run_id: str, question: str, exc: BaseException, *,
              chart_id: Optional[str] = None,
              user_id: Optional[str] = None,
              versions: Optional[dict] = None) -> Optional[Path]:
    """Log a crashed/aborted turn as an ``event="error"`` row so even failures are
    joinable by run_id (S172 crash-invisibility fix). Minimal by design -- no
    result dict exists on this path. Never raises."""
    try:
        if not enabled():
            return None
        rec = {
            "trace_log_version": TRACE_LOG_VERSION,
            "event": "error",
            "outcome": "ERROR",
            "run_id": run_id,
            "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "chart_id": chart_id,
            "user_id": user_id,
            "schema_version": (versions or {}).get("schema_version"),
            "git_sha": (versions or {}).get("git_sha"),
            "question": question,  # user's own query; free text, may contain PII
            "error_type": type(exc).__name__,
            "error_msg": str(exc)[:500],
        }
        return _append(rec)
    except Exception as e:  # noqa: BLE001 -- telemetry must never break anything
        logger.warning("trace_log.log_error failed: %s: %s", type(e).__name__, e)
        return None


# S180 -- T2 full-content capture for the web Q&A path. T1 (events) is PII-free
# structure; this keeps INPUT + INTERMEDIATE + OUTPUT per run_id so real user
# questions can be debugged later. Lives in the SAME sqlite file as T1 (so it
# shares the persistent volume) and joins to events on run_id.
# Kill-switch: ASTRO_QA_CONTENT_CAPTURE=0.
_QA_CONTENT_DDL = """
CREATE TABLE IF NOT EXISTS qa_content (
    run_id TEXT PRIMARY KEY,
    ts TEXT,
    chart_id TEXT,
    user_id TEXT,
    question TEXT,
    answer_text TEXT,
    refused INTEGER,
    declined TEXT,
    model TEXT,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    cost_usd REAL,
    payload_json TEXT,
    segment_ids TEXT,
    unit_ids TEXT,
    payload_hash TEXT,
    corpus_version TEXT
)
"""
# Reproducible-by-reference columns (added after the first release): an existing
# live table lacks them, so each is added idempotently (duplicate-column errors
# are swallowed).
_QA_CONTENT_NEW_COLUMNS = ("segment_ids", "unit_ids", "payload_hash", "corpus_version")

_CORPUS_VERSION_CACHE: Optional[str] = None


def corpus_version() -> Optional[str]:
    """First 16 hex chars of sha256(chapter_index_bphs.json bytes +
    domain_tags_bphs.json bytes), memoized. The integrity anchor: if either corpus
    file changes, a later replay sees a different value. None on read failure."""
    global _CORPUS_VERSION_CACHE
    if _CORPUS_VERSION_CACHE is None:
        import hashlib
        try:
            h = hashlib.sha256()
            for name in ("chapter_index_bphs.json", "domain_tags_bphs.json"):
                h.update((_REPO_ROOT / "data" / name).read_bytes())
            _CORPUS_VERSION_CACHE = h.hexdigest()[:16]
        except Exception as e:  # noqa: BLE001 -- fail open
            logger.warning("corpus_version failed: %s: %s", type(e).__name__, e)
            return None
    return _CORPUS_VERSION_CACHE


def corpus_payload_hash(segments: list, units: list) -> str:
    """sha256 over the canonical JSON of the CORPUS TEXT the interpreter saw:
    [[segment_id, sha256(segment text)] for each KEPT segment, in payload order] +
    [[unit_id, sha256(unit text)] for each whole-chapter unit, in payload order].
    It does NOT cover the fact block, question or system prompt (the fully
    assembled prompt string is not exposed on the result); the fact block is
    hashed separately as ``fact_block_sha256`` inside payload_json."""
    import hashlib

    def _h(t):
        return hashlib.sha256((t or "").encode("utf-8")).hexdigest()
    canon = {
        "segments": [[s.get("segment_id"), s.get("text_sha256") or _h(s.get("text"))]
                     for s in segments if s.get("kept")],
        "units": [[u.get("unit_id"), _h(u.get("text"))] for u in units],
    }
    return hashlib.sha256(json.dumps(canon, sort_keys=True, ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


def qa_content_enabled() -> bool:
    return os.environ.get("ASTRO_QA_CONTENT_CAPTURE", "1").strip().lower() not in _DISABLED_VALUES


def _shrink(o: Any, depth: int = 0) -> Any:
    """JSON-safe copy with long strings truncated (segment texts etc.)."""
    if depth > 8:
        return str(o)[:200]
    if isinstance(o, str):
        return o if len(o) <= 400 else o[:400] + "...[truncated]"
    if isinstance(o, dict):
        return {str(k): _shrink(v, depth + 1) for k, v in o.items()}
    if isinstance(o, (list, tuple, set)):
        return [_shrink(v, depth + 1) for v in list(o)[:500]]
    if isinstance(o, (int, float, bool)) or o is None:
        return o
    return str(o)[:400]


def log_qa_content(run_id: str, *, question: str, answer_text: Optional[str],
                   result: Optional[dict], birth: Optional[dict] = None,
                   history: Any = None, chart_id: Optional[str] = None,
                   user_id: Optional[str] = None,
                   cost_usd: Optional[float] = None) -> Optional[Path]:
    """Persist one T2 full-content row (PII allowed, gitignored volume). Returns
    the DB path, or None when disabled. MAY raise -- callers wrap it fail-open."""
    if not qa_content_enabled():
        return None
    import sqlite3
    result = result or {}
    trace = result.get("trace") or {}
    usage = result.get("usage") or {}
    payload = {
        "birth": birth,
        "history": history,
        "plan": result.get("plan"),
        "plan_before_gate": trace.get("plan_before_gate"),
        "declined": result.get("declined"),
        "dropped_domains": result.get("dropped_domains"),
        "unit_ids": trace.get("unit_ids"),
        "per_domain_units": trace.get("per_domain_units"),
        "refused_at": trace.get("refused_at"),
        "interpreter_refused": trace.get("interpreter_refused"),
        "silent_on": result.get("silent_on"),
        "kept_claims": result.get("kept_claims"),
        "dropped_claims": result.get("dropped_claims"),
        "usage": usage,
        "tokens": result.get("tokens"),
        "trace": trace,
    }
    # Reproducible-by-reference (fail-open): COMPLETE id lists + hashes, taken
    # BEFORE _shrink so nothing is truncated/capped.
    seg_ids = unit_ids = p_hash = fb_hash = None
    try:
        import hashlib
        pl = trace.get("payload") or {}
        segs = pl.get("segments") or []
        units = pl.get("units") or []
        seg_ids = [s.get("segment_id") for s in segs if s.get("kept")]
        unit_ids = list(trace.get("unit_ids") or
                        [u.get("unit_id") for u in units])
        p_hash = corpus_payload_hash(segs, units)
        fb = trace.get("fact_block")
        if isinstance(fb, str):
            fb_hash = hashlib.sha256(fb.encode("utf-8")).hexdigest()
    except Exception as e:  # noqa: BLE001 -- never break logging
        logger.warning("qa_content reference capture failed: %s: %s", type(e).__name__, e)
        seg_ids = unit_ids = p_hash = fb_hash = None
    c_ver = corpus_version()
    shrunk = _shrink(payload)
    shrunk.update({"segment_ids": seg_ids, "unit_ids": unit_ids,
                   "payload_hash": p_hash, "fact_block_sha256": fb_hash,
                   "corpus_version": c_ver})
    payload_json = json.dumps(shrunk, ensure_ascii=False, default=str)
    path = _sqlite_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=5.0)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute(_QA_CONTENT_DDL)
        for col in _QA_CONTENT_NEW_COLUMNS:
            try:
                conn.execute(f"ALTER TABLE qa_content ADD COLUMN {col} TEXT")
            except sqlite3.OperationalError as e:
                if "duplicate column" not in str(e).lower():
                    raise
        conn.execute(
            "INSERT OR REPLACE INTO qa_content(run_id, ts, chart_id, user_id, "
            "question, answer_text, refused, declined, model, prompt_tokens, "
            "completion_tokens, cost_usd, payload_json, segment_ids, unit_ids, "
            "payload_hash, corpus_version) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (run_id,
             datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
             chart_id, user_id, question, answer_text,
             1 if result.get("refused") else 0,
             json.dumps(_shrink(result.get("declined")), ensure_ascii=False, default=str),
             result.get("model"), _as_int(usage.get("prompt_tokens")),
             _as_int(usage.get("completion_tokens")), _as_real(cost_usd),
             payload_json,
             json.dumps(seg_ids) if seg_ids is not None else None,
             json.dumps(unit_ids) if unit_ids is not None else None,
             p_hash, c_ver))
        conn.commit()
    finally:
        conn.close()
    return path


def log_feedback(run_id: str, rating: str, *, reason: Optional[str] = None,
                 chart_id: Optional[str] = None, user_id: Optional[str] = None,
                 versions: Optional[dict] = None) -> Optional[Path]:
    """Append an ``event="feedback"`` row for a rated answer, joined to its turn by
    run_id (S172). It arrives on a LATER rerun than the answer -- possibly a later
    UTC day / file -- so the rollup joins by run_id and takes the LATEST rating per
    run_id. That makes feedback idempotent at the rollup layer, so this hot path
    only ever appends (no read-modify-write, safe under concurrency). Never raises.

    rating: "up" | "down". reason: optional free text (may contain PII)."""
    try:
        if not enabled():
            return None
        rec = {
            "trace_log_version": TRACE_LOG_VERSION,
            "event": "feedback",
            "run_id": run_id,
            "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "chart_id": chart_id,
            "user_id": user_id,
            "schema_version": (versions or {}).get("schema_version"),
            "git_sha": (versions or {}).get("git_sha"),
            "rating": rating,
            "reason": reason,
        }
        return _append(rec)
    except Exception as e:  # noqa: BLE001 -- telemetry must never break anything
        logger.warning("trace_log.log_feedback failed: %s: %s", type(e).__name__, e)
        return None


def log_palm_reading(run_id: str, *, chart_id: Optional[str] = None,
                     flagged: Optional[list] = None,
                     validation_passed: Optional[bool] = None,
                     hands: Optional[dict] = None,
                     supported: Optional[int] = None,
                     unsupported: Optional[int] = None,
                     absent: Optional[int] = None,
                     sources: Optional[int] = None,
                     claims: Optional[int] = None,
                     user_id: Optional[str] = None,
                     versions: Optional[dict] = None) -> Optional[Path]:
    """Append an ``event="palm_reading"`` row for a palm-reading generation (S172),
    folding the dogfood capture into the one trace stream, joined by run_id to its
    full-content markdown block. PII-FREE: structural counts/flags only -- no palm
    descriptions, no reading text. Never raises."""
    try:
        if not enabled():
            return None
        rec = {
            "trace_log_version": TRACE_LOG_VERSION,
            "event": "palm_reading",
            "run_id": run_id,
            "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "chart_id": chart_id,
            "user_id": user_id,
            "schema_version": (versions or {}).get("schema_version"),
            "git_sha": (versions or {}).get("git_sha"),
            "flagged": list(flagged or []),
            "validation_passed": validation_passed,
            "hands": hands or {},
            "supported": supported,
            "unsupported": unsupported,
            "absent": absent,
            "sources": sources,
            "claims": claims,
        }
        return _append(rec)
    except Exception as e:  # noqa: BLE001 -- telemetry must never break anything
        logger.warning("trace_log.log_palm_reading failed: %s: %s", type(e).__name__, e)
        return None
