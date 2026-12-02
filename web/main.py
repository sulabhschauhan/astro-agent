"""Thin HTTP skin over the UNCHANGED astrology pipeline (S129 Path B, S174 plan).

All logic lives in agent/astro; this module only validates requests and calls
web.service. No auth yet (Phase 3): user_id is always None.
Run: uvicorn web.main:app --reload
"""
from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from web import service
from web.models import (AskRequest, AskResponse, ChartRequest, ChartResponse,
                        FeedbackRequest, FriendCompatRequest,
                        FriendCompatResponse, PlaceCandidate)

# Load OPENAI_API_KEY (and any other secrets) from the repo-root .env -- the
# project's existing load_dotenv pattern -- so `uvicorn web.main:app` picks up
# the key with no shell setup. The OpenAI client is created per request, so
# loading here (before the app serves anything) is sufficient. S174.
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

app = FastAPI(title="Astro Agent API")
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_methods=["*"], allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/chart", response_model=ChartResponse)
def chart(req: ChartRequest):
    try:
        _, chart_id, kundali = service.compute_chart(req)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"chart failed: {exc}")
    return {"chart_id": chart_id or None, "kundali": kundali}


@app.post("/api/ask", response_model=AskResponse)
def ask(req: AskRequest):
    try:
        return service.answer(req.birth, req.question, req.history)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"answer failed: {exc}")


@app.post("/api/friendship", response_model=FriendCompatResponse)
def friendship(req: FriendCompatRequest):
    """Two-chart platonic friendship reading (reduced synastry, no score)."""
    try:
        return service.friend_compatibility(req.you, req.friend)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"friendship read failed: {exc}")


@app.get("/api/places", response_model=list[PlaceCandidate])
def places(q: str = ""):
    """Standardized location suggestions for the birth-place autocomplete."""
    return service.place_candidates(q)


@app.post("/api/feedback")
def feedback(req: FeedbackRequest):
    service.feedback(req.run_id, req.rating, req.reason)
    return {"ok": True}


# Serve the built React UI (web-ui/dist) from the SAME container in production.
# Mounted LAST so /health and /api/* keep priority; guarded so local dev (where
# Vite serves the UI separately and no dist exists) is unaffected. html=True
# serves index.html at "/" -- the SPA is a single view, so that is enough.
_UI_DIST = Path(__file__).resolve().parents[1] / "web-ui" / "dist"
if _UI_DIST.is_dir():
    app.mount("/", StaticFiles(directory=str(_UI_DIST), html=True), name="ui")
