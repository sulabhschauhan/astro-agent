"""Thin HTTP skin over the UNCHANGED astrology pipeline (S129 Path B, S174 plan).

All logic lives in agent/astro; this module only validates requests and calls
web.service. No auth yet (Phase 3): user_id is always None.
Run: uvicorn web.main:app --reload
"""
from __future__ import annotations

import logging
import os
import secrets
import time
from collections import defaultdict, deque
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from starlette.middleware.sessions import SessionMiddleware

from agent.astro import accounts
from web import auth, service
from web.auth import current_user, require_user
from web.models import (AskRequest, AskResponse, ChartRequest, ChartResponse,
                        FeedbackRequest, FriendCompatRequest,
                        FriendCompatResponse, MarriageCompatRequest,
                        MarriageCompatResponse, MeResponse, PlaceCandidate,
                        TeaserRequest, TeaserResponse, TodayRequest,
                        TodayResponse, YearAheadRequest, YearAheadResponse)

log = logging.getLogger(__name__)

# Load OPENAI_API_KEY (and any other secrets) from the repo-root .env -- the
# project's existing load_dotenv pattern -- so `uvicorn web.main:app` picks up
# the key with no shell setup. The OpenAI client is created per request, so
# loading here (before the app serves anything) is sufficient. S174.
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

app = FastAPI(title="Astro Agent API")

# Signed-cookie sessions carry only `user_id` (S176 auth). The secret MUST be
# set in production (ASTRO_SESSION_SECRET) so logins survive a restart; a random
# per-process fallback keeps local dev working but logs a warning.
_session_secret = os.environ.get("ASTRO_SESSION_SECRET")
if not _session_secret:
    _session_secret = secrets.token_urlsafe(32)
    log.warning("ASTRO_SESSION_SECRET not set -- using an ephemeral key "
                "(logins will not survive a restart).")
# https_only should be ON in production (Railway serves HTTPS) so the cookie is
# Secure; default OFF for local http dev. Set ASTRO_SESSION_HTTPS_ONLY=1 in prod.
_https_only = os.environ.get("ASTRO_SESSION_HTTPS_ONLY", "0") == "1"
app.add_middleware(SessionMiddleware, secret_key=_session_secret,
                   same_site="lax", https_only=_https_only)

# allow_credentials=True so the SPA can send the session cookie; cannot be used
# with allow_origins=["*"], hence the explicit localhost regex.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)

app.include_router(auth.router)


@app.on_event("startup")
def _startup():
    try:
        accounts.init_db()
    except Exception:  # noqa: BLE001 -- never block startup on the accounts DB
        log.warning("accounts.init_db failed", exc_info=True)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/me", response_model=MeResponse)
def me(request: Request):
    """Auth + credit state for the SPA (anonymous -> authenticated: false)."""
    # JSONResponse bypasses response_model filtering so name/email/picture
    # (not on MeResponse; models.py is out of this change's scope) reach the UI.
    return JSONResponse(auth.auth_status(current_user(request)))


@app.post("/api/chart", response_model=ChartResponse)
def chart(req: ChartRequest, user_id: str = Depends(require_user)):
    """Compute the chart. Login-gated: this is the 'Calculate/Proceed' step
    that reveals the reading experience (S176 flow)."""
    try:
        _, chart_id, kundali = service.compute_chart(req, user_id=user_id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"chart failed: {exc}")
    return {"chart_id": chart_id or None, "kundali": kundali}


# --- Free pre-login reveal (S178) -------------------------------------------
# Deterministic, no LLM -> no spend. The only abuse surface is the geocode +
# chart compute, so a light in-memory per-IP sliding window guards it. Memory
# only (resets on redeploy/per-worker) -- fine for a pilot; not a security
# control, just a courtesy throttle on an un-authed compute endpoint.
_TEASER_HITS: dict[str, deque] = defaultdict(deque)
_TEASER_WINDOW_S = 300
_TEASER_MAX = 20


def _teaser_rate_ok(ip: str) -> bool:
    now = time.time()
    dq = _TEASER_HITS[ip]
    while dq and now - dq[0] > _TEASER_WINDOW_S:
        dq.popleft()
    if len(dq) >= _TEASER_MAX:
        return False
    dq.append(now)
    return True


@app.post("/api/teaser", response_model=TeaserResponse)
def teaser(req: TeaserRequest, request: Request):
    """Free, PRE-LOGIN 'nature & behaviour' reveal (S178). NOT login-gated:
    anyone can compute their chart + a deterministic temperament read before
    signing up (the value-first hook). No LLM -> no credit charge. If the caller
    happens to be logged in, their birth is saved as their profile."""
    ip = (request.client.host if request.client else "") or "anon"
    if not _teaser_rate_ok(ip):
        raise HTTPException(status_code=429,
                            detail="Too many reveals just now -- please wait a moment.")
    try:
        return service.nature_teaser(req, user_id=current_user(request))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"reveal failed: {exc}")


@app.post("/api/today", response_model=TodayResponse)
def today(req: TodayRequest, request: Request, user_id: str = Depends(require_user)):
    """Daily 'weather for your chart' (S178 Phase 3.1). LOGIN-gated (S182,
    reverses S178 GATE #4) but NOT credit-charged: deterministic, no LLM, no
    forecast of events. Rate-limited like the reveal. Saves the profile."""
    ip = (request.client.host if request.client else "") or "anon"
    if not _teaser_rate_ok(ip):
        raise HTTPException(status_code=429,
                            detail="Too many requests just now -- please wait a moment.")
    try:
        return service.today(req, as_of=req.as_of, user_id=user_id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"today failed: {exc}")


@app.post("/api/year-ahead", response_model=YearAheadResponse)
def year_ahead(req: YearAheadRequest, request: Request,
               user_id: str = Depends(require_user)):
    """Varshaphal 'Year Ahead': the annual (solar-return) overview -- governing
    theme, the life area in focus, and the timeline through the year, plus a
    plain-English reading. LOGIN-gated (S182) like today/marriage/friendship but
    NOT credit-charged: the deep, corpus-grounded version is Ask. Rate-limited
    like the reveal (the LLM reading is bounded to the readings switch)."""
    ip = (request.client.host if request.client else "") or "anon"
    if not _teaser_rate_ok(ip):
        raise HTTPException(status_code=429,
                            detail="Too many requests just now -- please wait a moment.")
    try:
        return service.year_ahead(req, as_of=req.as_of, user_id=user_id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"year ahead failed: {exc}")


@app.post("/api/ask", response_model=AskResponse)
def ask(req: AskRequest, request: Request, user_id: str = Depends(require_user)):
    """Answer a question. Login-gated AND credit-gated: the free grant caps
    real spend at $1/user (shown as 10 credits). The cost is metered inside
    service.answer after the pipeline runs (token usage is post-hoc), so a user
    may overshoot by at most one question -- accepted (S176)."""
    if not accounts.has_credits(user_id):
        raise HTTPException(
            status_code=402,
            detail="Out of free credits. You've used your 10 free credits.")
    try:
        return service.answer(req.birth, req.question, req.history,
                              user_id=user_id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"answer failed: {exc}")


@app.post("/api/friendship", response_model=FriendCompatResponse)
def friendship(req: FriendCompatRequest, request: Request,
               user_id: str = Depends(require_user)):
    """Two-chart platonic friendship reading (reduced synastry, no score).
    LOGIN-gated (S182, reverses S178 GATE #4) but NOT credit-charged:
    deterministic, no LLM cost. user_id is telemetry-only."""
    try:
        return service.friend_compatibility(
            req.you, req.friend, user_id=user_id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"friendship read failed: {exc}")


@app.post("/api/marriage", response_model=MarriageCompatResponse)
def marriage(req: MarriageCompatRequest, request: Request,
             user_id: str = Depends(require_user)):
    """Marriage Compatibility (Guna Milan): 36-point Ashtakoot + Mangal status.
    Deterministic, no LLM cost: LOGIN-gated (S182) like /api/friendship but
    NOT credit-charged. user_id is telemetry-only."""
    try:
        return service.marriage_compatibility(
            req.you, req.partner, you_role=req.you_role,
            user_id=user_id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"marriage read failed: {exc}")


@app.get("/api/places", response_model=list[PlaceCandidate])
def places(q: str = ""):
    """Standardized location suggestions for the birth-place autocomplete."""
    return service.place_candidates(q)


_LEGAL_DIR = Path(__file__).resolve().parent / "legal"


def _legal_page(name: str) -> FileResponse:
    path = _LEGAL_DIR / name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="not found")
    return FileResponse(path, media_type="text/html")


# Legal pages (S177). Registered ABOVE the SPA catch-all at the bottom of this
# file so they resolve before the index.html fallthrough.
@app.get("/privacy", include_in_schema=False)
def privacy():
    return _legal_page("privacy.html")


@app.get("/terms", include_in_schema=False)
def terms():
    return _legal_page("terms.html")


@app.post("/api/feedback")
def feedback(req: FeedbackRequest):
    service.feedback(req.run_id, req.rating, req.reason)
    return {"ok": True}


# Serve the built React UI (web-ui/dist) from the SAME container in production.
# Registered LAST so /health, /api/*, /privacy and /terms keep priority; guarded
# so local dev (where Vite serves the UI separately and no dist exists) is
# unaffected. The SPA now uses client-side routing (BrowserRouter: /ask, /today,
# ...), so a single "/" mount is no longer enough -- a refresh or shared deep
# link must still return index.html. This catch-all serves a real build file
# when one exists (JS/CSS/fonts/favicon) and otherwise falls back to index.html.
_UI_DIST = Path(__file__).resolve().parents[1] / "web-ui" / "dist"
if _UI_DIST.is_dir():
    _UI_INDEX = _UI_DIST / "index.html"
    _UI_ROOT = _UI_DIST.resolve()

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str) -> FileResponse:
        if full_path:
            candidate = (_UI_DIST / full_path).resolve()
            # Path-traversal guard: never serve a file outside the dist root.
            if candidate.is_relative_to(_UI_ROOT) and candidate.is_file():
                return FileResponse(candidate)
        return FileResponse(_UI_INDEX)
