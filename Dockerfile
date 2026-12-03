# Astrology web app -- single container that serves the FastAPI API AND the
# built React UI (S174 Phase 4). Two stages: build the React bundle with Node,
# then run it inside a lean Python image that also serves the static files.
#
# NOTE: not built/tested locally (no Docker on the dev box) -- the first real
# build happens on Railway. Iterate from the build/run logs if a dep or path
# needs adjusting.

# ---- Stage 1: build the React UI -> /ui/dist ----
FROM node:20-slim AS ui
WORKDIR /ui
COPY web-ui/package.json web-ui/package-lock.json ./
RUN npm ci
COPY web-ui/ ./
# The deployed UI and API share one origin (FastAPI serves both), so the bundle
# must call the API with RELATIVE URLs. Empty base -> api.ts uses "" -> "/api/...".
# (Local dev leaves this unset, so Vite uses the http://localhost:8000 default.)
ENV VITE_API_BASE=""
RUN npm run build

# ---- Stage 2: Python runtime (API + static UI) ----
FROM python:3.11-slim AS runtime
# No build toolchain needed: every pinned dep (pyswisseph, numpy, tiktoken,
# timezonefinder ...) ships a manylinux wheel, verified in the S176 build log,
# so the former gcc/g++ apt layer was removed to slim the image + speed builds.
WORKDIR /app

COPY requirements-web.txt ./
RUN pip install --no-cache-dir -r requirements-web.txt

# Application code + bundled data. Explicit COPYs (not COPY .) so the palm /
# ingestion / Streamlit trees and the gitignored caches never enter the image.
# data/ carries the committed .se1 ephemeris (data/ephe, ~3.5 MB) + the corpus
# JSONs; .dockerignore keeps the gitignored data caches out.
COPY agent/ ./agent/
COPY web/ ./web/
COPY data/ ./data/
# The credits layer (agent/astro/cost.py) reads the rate card at runtime;
# diagnostics/ is otherwise excluded by .dockerignore (which re-includes this
# one file).
COPY diagnostics/model_rates.json ./diagnostics/model_rates.json
COPY --from=ui /ui/dist ./web-ui/dist

# ASTRO_EPHE_PATH is explicit insurance; ephemeris_config already defaults to
# /app/data/ephe. The OpenAI key is NOT baked in -- set OPENAI_API_KEY in the
# Railway dashboard (load_dotenv finds no .env in the image, which is correct).
ENV ASTRO_EPHE_PATH=/app/data/ephe \
    PYTHONPATH=/app \
    ASTRO_TRACE_BACKEND=sqlite
# S176 auth/credits secrets are NOT baked in -- set them in the Railway dashboard:
#   ASTRO_SESSION_SECRET  (REQUIRED in prod: a long random string; signs the
#                          login cookie -- unset = ephemeral key, logins drop on
#                          restart)
#   ASTRO_SESSION_HTTPS_ONLY=1  (set in prod so the login cookie is Secure)
#   GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET / OAUTH_REDIRECT_BASE  (real Google
#                          login; without them the UI falls back to "coming soon")
# ASTRO_DEV_LOGIN is deliberately LEFT UNSET here so the dev-login stub is OFF in
# the image (it only turns on when ASTRO_DEV_LOGIN=1, for local testing).
#
# PERSISTENCE (S177): /app/data is BAKED, read-only app data (ephemeris, corpus,
# model_rates) -- do NOT mount a volume over it or the ephemeris disappears and
# charts break. Instead mount a persistent volume at a SEPARATE path (/app/appdata)
# and point the two writable SQLite DBs there via the Railway dashboard:
#   ASTRO_ACCOUNTS_DB=/app/appdata/accounts.sqlite        (credits + birth profiles)
#   ASTRO_TRACE_SQLITE_PATH=/app/appdata/telemetry.sqlite (telemetry)
# Both default to /app/data/*.sqlite (ephemeral) when unset -- fine locally, but a
# redeploy wipes them in prod without the volume + these overrides.

EXPOSE 8000
# Railway injects $PORT; default to 8000 for a plain `docker run`.
CMD ["sh", "-c", "uvicorn web.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
