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
# gcc/g++ only in case a C-extension (pyswisseph) has no manylinux wheel;
# kept minimal. Remove if the build proves wheels are available.
RUN apt-get update && apt-get install -y --no-install-recommends gcc g++ \
    && rm -rf /var/lib/apt/lists/*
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
COPY --from=ui /ui/dist ./web-ui/dist

# ASTRO_EPHE_PATH is explicit insurance; ephemeris_config already defaults to
# /app/data/ephe. The OpenAI key is NOT baked in -- set OPENAI_API_KEY in the
# Railway dashboard (load_dotenv finds no .env in the image, which is correct).
ENV ASTRO_EPHE_PATH=/app/data/ephe \
    PYTHONPATH=/app \
    ASTRO_TRACE_BACKEND=sqlite

EXPOSE 8000
# Railway injects $PORT; default to 8000 for a plain `docker run`.
CMD ["sh", "-c", "uvicorn web.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
