# Deploying the astrology web app (S174 Phase 4 — pilot)

One Docker image serves both the FastAPI API and the built React UI. SQLite only
(no Postgres yet); Google login deferred. Target host: **Railway**.

> Built + proven locally on S176 (2026-12-03): `docker build` succeeds and the
> container serves /health, /api/places, /api/chart, /api/friendship, the React
> UI, and a real paid /api/ask end-to-end. Image is 598 MB. Two fixes landed
> that first build (commit 1370ce5): httpx pinned to 0.27.2 (openai 1.52.0 vs
> httpx 0.29 `proxies` break) and the gcc/g++ apt layer dropped (all wheels).
> Railway should build the same Dockerfile cleanly.

## What's in the repo for this
- `Dockerfile` — 2 stages: Node builds `web-ui/` → `dist/`; a lean Python image
  installs `requirements-web.txt`, copies `agent/ web/ data/` + the built UI, and
  runs uvicorn. Serves the SPA at `/` and the API at `/api/*`, `/health`.
- `.dockerignore` — keeps the 100 MB vendor tree, node_modules, caches and the
  palm/ingestion/Streamlit trees out of the image.
- `requirements-web.txt` — the lean runtime set (no chromadb/streamlit/OCR).

## Your steps (Railway)
1. **Prereqs:** a Railway account (railway.app). The repo is already on GitHub.
2. **New project → Deploy from GitHub repo** → pick this repo and the branch you
   want to deploy (currently `wip/interpretive-pilot`).
3. Railway auto-detects the `Dockerfile` and builds it. (No Procfile/Nixpacks
   config needed.)
4. **Set the secret:** project → **Variables** → add `OPENAI_API_KEY = <your key>`.
   (The key is NOT in the image or git; the app reads it from the environment.)
   Optional: `ASTRO_TRACE_BACKEND` is already set to `sqlite` in the Dockerfile.
5. Railway builds, starts the container (it injects `$PORT`, which the app uses),
   and gives you a **public URL**. Open it — the birth form should load, and
   asking a question hits the real pipeline.
6. **Persistence (REQUIRED once the URL is shared — S177):** the container
   filesystem resets on each redeploy, so `accounts.sqlite` (credit balances +
   saved birth profiles) and `telemetry.sqlite` are wiped on deploy.
   **Do NOT mount a volume over `/app/data`** — that path holds baked, read-only
   app data (ephemeris, corpus, `model_rates.json`); a volume would shadow it and
   break charts. Instead:
   - Add a Railway **Volume** on the service, **mount path `/app/appdata`**.
   - Add two Railway **Variables** so the writable DBs land on the volume:
     - `ASTRO_ACCOUNTS_DB=/app/appdata/accounts.sqlite`
     - `ASTRO_TRACE_SQLITE_PATH=/app/appdata/telemetry.sqlite`
   - Redeploy. Verify: log in → spend a credit → redeploy → confirm the balance
     (and your auto-populated birth details) survive.

## After it's live
- The Claude-in-Chrome visual walkthrough needs a one-time in-extension
  site-permission grant (S174 found it blocks ALL sites, not just `localhost`).
  Headless Playwright + system Chrome is the working fallback for screenshots.
- First-request cold start is a few seconds (scale-to-zero on the free tier).
- Watch spend: each question is ~1–13¢ on gpt-6-luna. Free tier's $1/mo credit
  covers a light pilot; move to Hobby ($5/mo) under sustained traffic.

## Known follow-ups before this is "public-grade" (not blockers for a private pilot)
- Tighten API error responses (currently echo the exception text to the client).
- `requirements-web.txt` is hand-pinned; reconcile against a Linux `pip freeze`
  from the first successful build.
- Add a persistent volume + the Postgres migration when real concurrent traffic
  arrives (see docs/PRODUCTION_PLAN_S174.md §5).
