# LOGIN / ACCOUNTS / SQLITE T1 / RETENTION -- DESIGN PROPOSAL (S174)

STATUS: PROPOSAL ONLY. No code changed. Nothing here is ratified. Section 8 lists decisions reserved for Sulabh.
DECISION THIS SERVES: if Sulabh picks an auth mechanism + retention windows (Section 8) then build Phase A->D (Section 6), else stay anonymous with `user_id=None`.
TOKEN CEILING: n/a (docs-only).
Layer ownership (Working Style #8): accounts = a NEW Data-layer store plus a UI gate in `frontend/app.py`; SQLite T1 = Data layer, behind the unchanged `trace_log` public API; retention = an ops script. Nothing touches Retrieval/Prompt/pipeline.

Unverified: `scripts/trace_rollup.py` was only skimmed (it globs `diagnostics/trace/*.jsonl`, `iter_records`, `_default_paths(days)`); T2 retention was not found anywhere (none exists today).

## 1. Current state (cited)

- **Identity.** `agent/astro/fact_store.py::chart_identity_key(jd_ut, asc_lon_sidereal, exact)` = 16-hex sha256; returns "" when unavailable (caller skips caching). Does not fold ayanamsa (safe while constant). Computed ONCE in `frontend/app.py` (~L1816) and passed to the logger (S172, P-030).
- **user_id.** Already plumbed: every `trace_log` function (`log_trace`, `log_error`, `log_feedback`, `log_palm_reading`) takes `user_id` and every row carries it; every `app.py` call site passes `user_id=None`. Ratified S172: surrogate, nullable, OWNS chart_ids; the birth hash is NEVER the auth key; login DEFERRED.
- **Per-chart stores (gitignored):** `data/fact_cache/` (fact_store), `data/timeline_cache/` (timeline_store), `data/life_context_cache/<chart_id>.json` (life_context_store; marital/city persistence with no login). `.gitignore` already covers these, `diagnostics/trace/`, `diagnostics/qa_capture/`, `.env`, `data/sessions/`.
- **T1.** `agent/astro/trace_log.py`: one JSONL line per event (qa_turn / error / feedback / palm_reading) in `diagnostics/trace/<UTC-day>.jsonl`, via a single `_append(rec)` that opens the file in `"a"` mode per write. Kill-switch `ASTRO_TRACE_LOG=0`. Fail-open. Docstring is honest: `chart_id` is PSEUDONYMOUS, `question` is free text that may hold PII.
- **T2.** `agent/astro/qa_capture.py`: full-content Markdown at `diagnostics/qa_capture/<launch-utc>.md` (one file per app launch, `capture_turn`/`capture_error`), plus palm dogfood MD. Joined to T1 by `run_id` (minted before the try).
- **Consumer.** `scripts/trace_rollup.py` (+ `tests/astro/test_trace_rollup.py`) reads the JSONL; feedback last-write-wins dedup lives there ONLY (S172 d).
- **Frontend.** Streamlit is the sole surface through V1.1 (S72 lock). No FastAPI. Any auth must be Streamlit-compatible.
- **Concurrency risk.** Per-write `open(...,"a")` is not guaranteed atomic across processes on Windows for lines of arbitrary size (no O_APPEND atomicity guarantee for >PIPE_BUF-like sizes; interleaving/partial lines possible under multiple Streamlit sessions/processes). Single-user dev has not hit it; multi-user will. `iter_records` already counts bad lines, which is the symptom it would show.
- **Retention today:** none for T1 or T2 (both grow forever, gitignored only).

## 2. Account and identity design (item 1)

### 2.1 Principle
Keep the S172 model: **user_id (surrogate) --owns--> chart_id (birth-identity hash)**. Accounts live in their own store, never in telemetry files and never in the fact caches. Telemetry only ever sees `user_id`, never email.

### 2.2 Proposed store: `data/accounts.sqlite` (gitignored; separate DB file from telemetry)
```
users(
  user_id      TEXT PRIMARY KEY,      -- random UUID4/ULID, no derivation from email or birth
  created_at   TEXT NOT NULL,         -- UTC ISO
  status       TEXT NOT NULL,         -- active | disabled | deleted
  auth_kind    TEXT NOT NULL          -- per OPEN DECISION #1
)
user_identifiers(                      -- how a person is found at login; separate so it can be erased independently
  user_id      TEXT NOT NULL REFERENCES users,
  kind         TEXT NOT NULL,         -- 'email' | 'oidc_sub'
  lookup_hmac  TEXT NOT NULL UNIQUE,  -- HMAC-SHA256(server_key, normalised email): login lookup without storing plaintext
  email_enc    BLOB,                  -- OPTIONAL, only if we must send mail (magic link); encrypted at rest
  verified_at  TEXT
)
credentials(                           -- only if password auth chosen
  user_id TEXT REFERENCES users, hash TEXT NOT NULL  -- argon2id (or scrypt from stdlib hashlib if no dependency wanted)
)
user_charts(
  user_id  TEXT NOT NULL REFERENCES users,
  chart_id TEXT NOT NULL,             -- fact_store.chart_identity_key
  label    TEXT,                      -- user's own nickname for the chart ("me", "mother")
  claimed_at TEXT NOT NULL,
  PRIMARY KEY (user_id, chart_id)
)
sessions(token_hash TEXT PRIMARY KEY, user_id, expires_at, created_at)  -- only if not using a framework session
```
Notes:
- `chart_id` is deliberately NOT unique across users: two accounts may legitimately consult the same birth data. Ownership is a join row, not an exclusive claim. (See open decision on claim semantics.)
- Birth data itself is NOT stored here (it is re-entered or lives in existing per-chart stores). Only the hash is.
- Email is stored as an HMAC for lookup; the encrypted plaintext column exists only if the chosen mechanism must send mail.

### 2.3 Flow in Streamlit
1. App start: resolve `user_id` from the auth layer (or `None` = anonymous, today's behaviour).
2. After the chart is computed, `chart_id = chart_identity_key(...)` (unchanged). If `user_id` is set: `INSERT OR IGNORE INTO user_charts`. Anonymous users skip this.
3. `life_context_store` stays keyed by `chart_id` (unchanged). Optional later: gate load/save by ownership.
4. Replace the 5-6 `user_id=None` literals in `app.py` with `_user_id` from `st.session_state`. This is the entire frontend delta for telemetry.
5. Anonymous stays a first-class path (nullable) unless Sulabh decides otherwise.

### 2.4 Auth mechanism: options (NOT decided)
| Option | Pros | Cons |
|---|---|---|
| Streamlit native OIDC (`st.login`, Google etc.) | No password/secret storage by us; email from provider; least code | Needs an OIDC client id/secret + hosting redirect URI; Google-only audience; version-dependent |
| Magic link (email) | No passwords; no third party identity | Needs an SMTP/email provider + stored/encrypted email + token table; deliverability |
| Email + password | Self-contained | We own hashing, reset flow, lockout, breach liability; most code |
| Anonymous + device token only | Zero PII | No cross-device continuity; not really "login" |

## 3. SQLite T1 telemetry (item 2)

### 3.1 Why SQLite
WAL mode gives safe concurrent writers (single-writer, serialised by SQLite's lock, with busy timeout) across Streamlit sessions/processes on Windows; JSONL append does not. Stdlib `sqlite3` (3.45.1 present) -> no new dependency. Queryable by `run_id`/`chart_id`/`user_id`, which also makes retention and per-user erasure a DELETE instead of file surgery.

### 3.2 Schema: `data/telemetry.sqlite` (gitignored; separate from accounts.sqlite)
```
events(
  id          INTEGER PRIMARY KEY,
  run_id      TEXT NOT NULL,
  ts          TEXT NOT NULL,           -- UTC ISO, as in the JSONL
  event       TEXT NOT NULL,           -- qa_turn | error | feedback | palm_reading
  outcome     TEXT,                    -- derived outcome (nullable for non-qa events)
  chart_id    TEXT,
  user_id     TEXT,
  schema_version INTEGER,
  model       TEXT,
  cost_usd    REAL,
  question    TEXT,                    -- see Section 5 scrub decision
  rating      TEXT,                    -- feedback only
  payload     TEXT NOT NULL            -- full original JSON row, so nothing is lost / rollup stays row-compatible
) STRICT;
CREATE INDEX events_run ON events(run_id);
CREATE INDEX events_ts  ON events(ts);
CREATE INDEX events_chart ON events(chart_id);
CREATE INDEX events_user ON events(user_id);
```
Rule: **`payload` holds the exact dict that today's `_append` serialises**; promoted columns are redundant projections for indexing/retention. This keeps `trace_rollup.aggregate(records)` unchanged (it receives dicts either way). Feedback stays append-only (S172 d): no UPDATE, dedup remains in the rollup.

### 3.3 Writer
Replace only the body of `_append(rec)` (the sink), leaving `log_trace/log_error/log_feedback/log_palm_reading`, their signatures and fail-open behaviour intact. Connection per call (cheap; Streamlit reruns are short), `PRAGMA journal_mode=WAL; busy_timeout=5000`, one INSERT in a transaction. Kill-switch `ASTRO_TRACE_LOG=0` unchanged. A second env switch (proposed `ASTRO_TRACE_BACKEND=jsonl|sqlite|both`) governs the cut-over.

### 3.4 Rollup
Add an `iter_records_sqlite(since)` yielding `json.loads(payload)` dicts; `aggregate`/`render` untouched. `_default_paths(days)` equivalent becomes a `WHERE ts >= ?`. CLI keeps accepting JSONL files so historical files remain analysable.

### 3.5 Migration from JSONL
1. One-shot `scripts/migrate_trace_jsonl_to_sqlite.py` (dry-run default, idempotent via a UNIQUE(run_id,event,ts) guard or a "migrated" marker table; bad lines counted and skipped, never fatal; keeps `*.jsonl` untouched).
2. Dual-write phase (`both`) for a soak period; compare row counts per day.
3. Cut over to `sqlite`; archive (do not delete) JSONL under retention rules.

## 4. Retention and rotation (item 3)

Principle: telemetry exists to measure routing/cost/outcome health, not to be a user archive. Shorter is safer; the windows below are PLACEHOLDERS for Sulabh (Section 8), not recommendations of fact.

| Data | Contains | Proposed knob | Mechanism |
|---|---|---|---|
| T1 events | pseudonymous chart_id, user_id, `question` free text, counts/cost | `T1_RETENTION_DAYS` (+ shorter `T1_QUESTION_RETENTION_DAYS` for the free-text column) | SQL: `UPDATE events SET question=NULL` after the short window (payload copy also scrubbed), `DELETE` after the long window |
| T2 qa_capture / dogfood MD | full question, answer, fact block, birth-derived content | `T2_RETENTION_DAYS` (shortest) | file mtime sweep script; one file per launch so granularity is per-launch |
| Aggregates | rollup outputs (no per-user rows) | keep indefinitely | `trace_rollup` snapshots to `diagnostics/runs/` already convention |
| Accounts | users/identifiers/user_charts | until account deletion | see erasure |

Rotation: T1 SQLite needs no daily rotation (indexed by `ts`); run `PRAGMA wal_checkpoint(TRUNCATE)` + optional `VACUUM` after bulk deletes. Legacy JSONL files rotate by day naturally; sweep them under the T1 window.

Erasure (account deletion): `DELETE FROM events WHERE user_id=?`; scrub `payload`; remove user's T2 files (needs a `user_id` or `run_id` line in the T2 header -- `run_id` already stamped, so map run_ids from T1 first); delete `user_charts`/identifiers; per-chart caches (`life_context`, fact, timeline) deleted only for charts no other user owns. Anonymous rows (`user_id` NULL) cannot be tied to a person, so they are only governed by the time windows.

Ops: a `scripts/retention_sweep.py` (dry-run default, prints counts, never touches git-tracked paths), run manually or via scheduler -- scheduling is an open decision.

## 5. Privacy hardening of T1 (docstring-flagged items)
- `chart_id` is a deterministic hash of birth data -> enumerable by anyone who guesses a birth date/time/place. Option: store `HMAC(server_secret, chart_id)` in telemetry only (keeps joins within the DB, breaks cross-reference with the fact-cache filenames and with T2 unless T2 carries the same HMAC). Costs: loses direct grep-from-cache-file join. OPEN DECISION.
- `question` is free text that can contain names/dates. Options: keep raw for a short window then NULL; or hash/length-only from day one (loses the ability to read failures, which is the main debugging value; T2 already has the text for the short window).
- Never write email, birth date/time/place, or names into T1. The accounts DB is the only place identifiers live.

## 6. Phased migration plan
- **Phase A (SQLite sink, no accounts).** Add `telemetry.sqlite` writer behind `_append`; `ASTRO_TRACE_BACKEND=both`; tests: concurrent-writer test (N processes/threads, assert no lost/partial rows), kill-switch, fail-open when DB locked/corrupt, rollup parity on identical input (JSONL vs SQLite give equal summaries). Risk: low; fully reversible by flag.
- **Phase B (backfill + cutover).** Migration script, soak, switch default to `sqlite`, JSONL becomes read-only archive.
- **Phase C (accounts).** `accounts.sqlite` + chosen auth + `user_id` threading in `app.py`; `user_charts` claim on chart compute; anonymous path preserved. Tests: no PII in telemetry rows; anonymous parity; ownership join; auth failure fails to anonymous-or-block per decision.
- **Phase D (retention).** `retention_sweep.py` + erasure routine + tests on a temp DB/dir (never real data).
- Close-out per Working Style #36: once a phase ships, delete its Carry-Forward entry in the same commit.

## 7. Security considerations
- **Secrets** (HMAC server key, OIDC client secret, SMTP creds, field-encryption key): environment variables loaded from a gitignored `.env` (already ignored); never in repo, never in telemetry, never in `data/sessions/`. Rotation requires a key-id column if encryption/HMAC keys must ever change (HMAC lookup would otherwise orphan all accounts -> store `key_id`).
- **Email privacy:** stored only in `accounts.sqlite`; HMAC for lookup, encrypted only if mail must be sent; never in logs/T1/T2 headers; not shown in UI beyond the user's own session.
- **Birth data never committed:** both new DBs live under gitignored paths (`data/accounts.sqlite`, `data/telemetry.sqlite` must be ADDED to `.gitignore`, plus `-wal`/`-shm` suffixes -- currently NOT ignored; verify before first write). Tests use `tmp_path` only.
- **Password path (if chosen):** argon2id/scrypt, per-user salt, constant-time compare, rate limiting/lockout, no password in any log.
- **Sessions:** Streamlit `session_state` is per-browser-session and lost on reload; persistent login needs a signed cookie/token (Streamlit has no first-class cookie API; native `st.login` handles this). Token stored hashed.
- **Authorization:** every per-chart read (life_context etc.) is by `chart_id` today with no ownership check; once accounts exist decide whether ownership is enforced (OPEN DECISION) -- a guessable hash is a weak capability.
- **Windows file perms / backup:** the SQLite files contain account data; keep out of OneDrive-synced folders and out of any backup bundle that is shared.
- **Fail-open vs fail-closed:** telemetry stays fail-open (never break an answer); auth fails closed.

## 8. OPEN DECISIONS FOR SULABH (surfaced, NOT decided)
1. **Auth mechanism:** Streamlit-native OIDC (Google) / magic-link email / email+password / stay anonymous (device token only).
2. **Is login required, or optional?** Does anonymous use (`user_id=None`) remain permitted indefinitely?
3. **Where secrets live:** `.env` gitignored vs OS keyring vs a hosted secrets manager (depends on where the app is deployed -- deployment is out of scope per S72).
4. **Email storage form:** HMAC-only (cannot mail), or HMAC + encrypted plaintext (can mail), or provider-held (OIDC).
5. **Email provider/SMTP** (only if magic link or password reset).
6. **Retention windows:** T1 (days), T1 `question` free text (days), T2 (days), accounts-after-inactivity (if any).
7. **Telemetry privacy hardening:** HMAC `chart_id` in T1? scrub/hash `question` immediately, after N days, or never?
8. **Chart claim semantics:** may several users hold the same `chart_id`? Can a user claim any chart by entering birth data (weak proof), or only charts they created?
9. **Authorization on per-chart stores:** enforce ownership for life_context/fact reads once accounts exist, or keep chart_id as an open key?
10. **Erasure semantics:** on account deletion, hard-delete T1/T2 rows and caches, or anonymise (NULL `user_id`, keep aggregates)?
11. **DB location/format:** one SQLite file vs separate `accounts.sqlite` and `telemetry.sqlite` (proposed: separate, so telemetry retention/backup never touches accounts); SQLite path under `data/`.
12. **Cut-over timing:** is Phase A (SQLite, no accounts) allowed to ship ahead of any auth decision? (It is independent and fixes the concurrency risk alone.)
13. **Retention scheduling:** manual script vs scheduled task.
14. **Legacy JSONL:** delete after backfill, or archive for N days?
