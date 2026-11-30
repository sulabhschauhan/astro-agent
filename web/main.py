"""Thin HTTP skin over the UNCHANGED astrology pipeline (S129 Path B, S174 plan).

All logic lives in agent/astro; this module only validates requests and calls
web.service. No auth yet (Phase 3): user_id is always None.
Run: uvicorn web.main:app --reload
"""
from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from web import service
from web.models import (AskRequest, AskResponse, ChartRequest, ChartResponse,
                        FeedbackRequest)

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


@app.post("/api/feedback")
def feedback(req: FeedbackRequest):
    service.feedback(req.run_id, req.rating, req.reason)
    return {"ok": True}
