# PRODUCTION WEB APP + DEPLOYMENT -- PLAN (S174)

STATUS: PLAN ONLY, awaiting Sulabh's approval. No code written. This plan is the "plan first, then decide" deliverable.

**What this reverses:** the S72 lock ("Streamlit is the sole frontend surface through V1 AND V1.1; no FastAPI/mobile/external API before V1.1 ships; deployment/hosting out of scope"). Sulabh is lifting it. On approval, S72 moves to the archive and a new Locked Decision records the production architecture.

**Decisions already made (S174):**
- Frontend = **React SPA (Vite)**, replacing Streamlit as the user-facing UI.
- Database = **Postgres** for production (chosen because it is specifically for *simultaneous/concurrent* users; SQLite's single-writer model is the risk a real deployment hits). SQLite stays for local dev + the existing per-chart caches.
- Auth = **Google OIDC** (ratified login decision #1; deployment is the trigger that un-defers it).
- Approach = **plan first**; build only after this is approved.

### AMENDMENT (S174, post-approval)
Plan APPROVED. Adjustments ratified by Sulabh:
- **Pilot DB = SQLite, NOT Postgres.** SQLite is kept for the whole pilot (simpler, no DB server, cheapest). Postgres becomes the documented upgrade for when real concurrent traffic arrives (§5 still holds as the upgrade path). So Phase 3 below ships accounts + telemetry on SQLite; the Postgres migration is its own later step.
- **Prod-prep items DONE (commit 8bcbd30):** full pinned dependency manifest (`requirements-full.txt`); hardcoded paths made env-overridable (`ASTRO_EPHE_PATH`, `ASTRO_TESSERACT_CMD`, `ASTRO_POPPLER_PATH`, Windows defaults kept).
- **Palm vision gpt-4o -> gpt-6-luna** stopgap applied (not tested; DeepSeek deferred until credits purchased). If luna is not image-capable, palm image-reading will not function until DeepSeek — acceptable for now since palm is not going live in the pilot without it.
- **Ephemeris data bundled** into committed `data/ephe/` (minimal verified 3.5 MB set), decoupled from the gitignored PyJHora tree. Done (commits dda94f8 -> 0d7ef85).
- **Hosting = Railway (managed PaaS), NOT a raw VPS.** Chosen over Hetzner because the user is new to ops and a managed platform removes patching/TLS/restarts/backups. Railway gives a persistent volume (needed for the SQLite file — serverless like Cloud Run can't host SQLite). **Measured footprint (2026-12-01):** the astrology pipeline loads in ~33 MB RSS (ephemeris mmapped, ChromaDB palm-only and not loaded), so Railway **Free (0.5 GB RAM) is sufficient for the astrology pilot**. Limiters to watch: Free's $1/mo usage credit (move to Hobby $5/mo under sustained traffic), and palm going live (ChromaDB loads -> needs more RAM). Scale path unchanged: same Docker image -> Cloud Run + Postgres later.

---

## 1. Target architecture

```
  Browser
    |
    v
  React SPA (Vite build, static)  --- served by nginx / the host's static layer
    |  HTTPS, JSON
    v
  FastAPI backend  ---------------------------------------------.
    |  (thin service layer; imports agent.astro.pipeline AS-IS)  |
    |                                                            |
    +--> answer_question() / palm / chart   (UNCHANGED pipeline) |
    +--> auth (Google OIDC) -> session cookie                    |
    +--> telemetry + accounts  --------> Postgres  <-------------'
                                         (+ per-chart caches on disk/volume)
```

Core principle (carries S129/S172 forward): **the pipeline is not rewritten.** FastAPI is a thin HTTP skin over `agent.astro.pipeline.answer_question` and the palm path. The five-stage flow, fact block, doctrine selection, calculators, `fact_store.chart_identity_key` all stay exactly as they are. This keeps every existing test valid and makes the web layer a swappable front door (the same reason S72 kept Path A as a revert target).

## 2. Backend (FastAPI)

- New package `web/` (or `api/`), separate from `agent/` so the pipeline stays importable and test-isolated.
- Endpoints (first cut):
  - `POST /api/chart` -- birth details in, computed chart identity + summary out.
  - `POST /api/ask` -- `{question, chart_ref, conversation}` -> runs `answer_question`, returns the answer + run_id. Long-running (LLM) -> async + a sensible timeout; consider streaming later.
  - `POST /api/palm` -- image upload -> palm path (keeps the S65/S66 human-confirm checkpoint in the UI flow).
  - `POST /api/feedback` -- thumbs up/down -> `trace_log.log_feedback`.
  - `GET /api/auth/login` + `/api/auth/callback` + `/api/auth/logout` -- Google OIDC.
  - `GET /api/me` / `GET /api/charts` -- the logged-in user's claimed charts.
- `user_id` (the S172 surrogate, currently always `None`) is populated from the session and threaded into `trace_log` + chart-claim writes. Anonymous stays allowed (ratified #2): no session -> `user_id=None`, same as today.
- Config via env (`.env` local, host secrets in prod): `OPENAI_API_KEY`, `GOOGLE_OIDC_CLIENT_ID/SECRET`, `DATABASE_URL`, `ASTRO_TRACE_BACKEND`, HMAC/session keys.

## 3. Frontend (React + Vite)

- SPA, built to static assets, calls the API with JSON + the session cookie.
- Views: birth-details entry, chart view, Q&A conversation (streamed answers + feedback buttons), palm upload + the confirm-descriptions step, "my charts" (when logged in), login/logout.
- No astrology logic in the frontend -- it only renders what the API returns (mirrors the "LLM/pipeline owns rigor" posture).
- Dev: Vite dev server proxied to FastAPI; prod: static bundle served by nginx (VPS) or the platform's static hosting.

## 4. Auth (Google OIDC)

- Authorization-code flow via the FastAPI backend; store only the OIDC `sub` (ratified #4 -- provider-held identity, no raw email held by us). Session = signed HTTP-only cookie (or short-lived JWT + refresh).
- `users` / `user_identifiers` / `user_charts` tables (from `docs/LOGIN_DESIGN_S174.md` §2), now in **Postgres** not SQLite.
- Chart claim = charts you created (ratified #8); `chart_id` stays an open key, ownership enforced on reads only once login is live (ratified #9).

## 5. Data layer (Postgres)

- **Accounts DB** and **telemetry** become Postgres schemas/databases (separate, ratified #11).
- Telemetry Phase A (already shipped as SQLite) ports cleanly: the `events` table's `payload TEXT` -> `JSONB`; promoted columns unchanged; `trace_log._append_sqlite` gains a Postgres sibling selected by `DATABASE_URL` (or an SQLAlchemy/`psycopg` backend). The rollup's `iter_records_sqlite` gets a Postgres reader; `aggregate()` is untouched (same dicts).
- This folds in the deferred **Phase B** (JSONL->DB backfill, parity-checked, archive-then-delete per ratified #14), **Phase C** (accounts), **Phase D** (retention: question scrub @90d, T2 @30d, ratified #6/#7/#10).
- Per-chart caches (`fact_cache`, `timeline_cache`, `life_context_cache`) stay on disk, so prod needs a **persistent volume** (not ephemeral container FS) or they move into Postgres later.

## 6. System dependencies + Docker (the real deployment gotcha)

The app is NOT a pure-Python service. The image MUST bundle:
- **swisseph `.se1` ephemeris files** (currently a hardcoded Windows path via `ephemeris_config.py` -> must become a configurable path inside the image).
- **Tesseract OCR** + **Poppler** (palm OCR; currently hardcoded `C:\Program Files\...` paths -> Linux packages `tesseract-ocr`, `poppler-utils`, path via env).
- Python 3.11 + `requirements.txt` (which, per its own header, is NOT complete -- a real `requirements.lock`/full manifest must be produced first: swisseph, streamlit(optional), openai, chromadb(parked but imported?), pytesseract, fastapi, uvicorn, psycopg, authlib, ...).
- **Palm vision model:** gpt-4o -> DeepSeek V4.1 Flash migration (hard deadline 14 Jan 2027) is now ON the critical path for a deployed palm feature. Flagged as a dependency, owned by Sulabh.
- Multi-stage Dockerfile: build React -> copy static; Python slim base + the apt system deps + app. Cold-start/image-size matters for scale-to-zero hosts (see §7).

## 7. Hosting -- research + recommendation (cheapest pilot, scalable later)

Shared/cPanel hosting (incl. Hostinger's cheap shared plans) is OUT: it can't run Docker or install Tesseract/Poppler/swisseph. We need a container host or a VPS. Current pricing (2026, verify live before buying -- figures conflict across sources):

| Option | Pilot cost | Scales? | Fit for this app |
|---|---|---|---|
| **VPS (Hetzner CX22)** | ~€4.5/mo flat | vertically now; split DB to managed later | Best pilot value. Docker Compose: FastAPI + Postgres + nginx on one box. No cold starts (good for demos/heavy image). Most ops (you patch/TLS/backup). |
| DigitalOcean Droplet | ~$6/mo ($4 US region) | same as VPS | Hetzner alternative if a US region is wanted; 1 GB tight, add swap. |
| Hostinger VPS (KVM) | <$9/mo on 2-yr prepay, renews ~$15 | vertically | Works (VPS, not their shared plans), but prepay-locked + high renewal; Hetzner/DO better value. |
| **Cloud Run + Neon PG** | ~$0 idle (free tiers) | auto, horizontally | Best *scale* story: scale-to-zero, managed. Catches: cold starts on a heavy image, request-timeout vs long LLM calls, Neon free tier sleeps. |
| Railway | $5/mo + usage ($5 credit) | auto | Simplest DX, managed PG included; always-on + DB runs past $5. |
| Render | $7/mo web + ~$6 PG | auto | Free tier spins down 15 min; egress pricey. |
| Fly.io | ~$2/machine, **managed PG from $38/mo** | auto | Docker-native + cheap compute, but managed Postgres is the cost trap (self-run PG to avoid). |

**Recommendation:** start the pilot on a **Hetzner VPS with Docker Compose** (FastAPI + Postgres + nginx, ~$5/mo flat, predictable, no cold-start pain), and build everything container-first so the scale-up path is a config swap, not a rewrite: when traffic grows, lift Postgres to **Neon** (managed, scale-to-zero) and move the app container to **Cloud Run** (auto-scale) -- same image, same `DATABASE_URL`. This gives cheapest-now + a clean, pre-planned scale path. If you'd rather never run a server, the all-managed alternative is **Cloud Run + Neon from day one** (near-$0 idle, more moving parts, cold starts).

Sources: scale-to-zero comparison (dev.to / gregale.dev), Cloud Run pricing (cloud.google.com/run/pricing), managed Postgres comparison (neon.com, gregale.dev, bytebase.com), PaaS comparison (render.com, techsy.io, pethost.dev), VPS comparison (dev.to Hetzner/DO/Linode/OVH, stoicvps.com, vpschart.com).

## 8. Phasing (each phase independently shippable + test-gated)

1. **Phase 1 -- API skin.** FastAPI over the pipeline (chart/ask/palm/feedback), no auth, `user_id=None`. Dockerfile with system deps; runs locally in a container. Pytest for the endpoints (pipeline mocked). *Deliverable: the app answers over HTTP in a container.*
2. **Phase 2 -- React SPA.** Vite frontend for the full flow against Phase 1. Streamlit retained as fallback/dev until parity. *Deliverable: usable web UI locally.*
3. **Phase 3 -- Postgres + auth.** PG backend for telemetry (port Phase A) + accounts; Google OIDC; `user_id` wiring; chart claim; retention (Phases B-D). *Deliverable: multi-user, logged-in, persistent.*
4. **Phase 4 -- Deploy.** Provision the host, secrets, persistent volume for caches + `.se1`, TLS, a deploy script / minimal CI. Palm needs the DeepSeek migration done to be live. *Deliverable: a public pilot URL.*

## 9. Open items to confirm before Phase 1

- **Hosting pick** (Hetzner-VPS-now vs Cloud-Run+Neon-now) -- affects Dockerfile + deploy only, not app code, so Phase 1-3 can proceed on the recommendation and be retargeted.
- **Full dependency manifest** -- `requirements.txt` is incomplete; a real locked manifest must be produced as Phase 1's first task (can't containerize without it).
- **ChromaDB in prod?** It's parked (palm-only, Cheiro). Confirm whether the deployed image ships the ChromaDB + vector store for palm, or palm launches without it initially.
- **Cost controls** -- OpenAI/DeepSeek spend per user once public (rate limits, per-session caps). Needs a policy before a public URL.
- **Domain name / TLS** -- needed at Phase 4.

## 10. Risks
- Heavy image (Tesseract+Poppler+swisseph+chromadb) -> slow cold starts hurt scale-to-zero hosts; favours the VPS pilot.
- Long LLM latency vs platform request timeouts -> may need async job + polling/streaming.
- Hardcoded Windows paths (`ephemeris_config.py`, Tesseract/Poppler) must become env-configurable before ANY container runs -- small but blocking.
- Real birth data now crosses a network + sits in a hosted DB -> the privacy posture (never-commit, pseudonymous chart_id, HMAC, retention) becomes load-bearing, not theoretical.
