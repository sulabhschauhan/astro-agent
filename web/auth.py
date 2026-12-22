"""Authentication for the web layer (S176): Google OIDC + a dev-login stub.

Ratified model (LOGIN_DESIGN_S174 §8): OIDC-Google, provider-held identity
(the OIDC `sub`), NEVER email+password, user_id is a random surrogate. The S174
design assumed Streamlit `st.login`; we are now on FastAPI + React, so the
mechanism is a server-side OAuth2 authorization-code flow (Authlib) with the
signed-cookie session carrying only `user_id`.

Two ways in:
  * GET  /api/auth/login     -> 302 to Google (real OIDC; needs GOOGLE_CLIENT_ID
                                /GOOGLE_CLIENT_SECRET + OAUTH_REDIRECT_BASE).
  * GET  /api/auth/callback  -> Google returns here; we verify the id_token,
                                take `sub`, get_or_create_user, set the session,
                                302 back to the SPA.
  * POST /api/auth/dev       -> DEV-ONLY stub (gated by ASTRO_DEV_LOGIN=1),
                                mints/looks-up a fake user so the whole
                                credits/auth flow is testable before Google
                                creds exist. Returns 404 in production.
  * POST /api/auth/logout    -> clears the session.

`current_user` (FastAPI dependency) reads `user_id` from the session; it is the
single choke point the paid endpoints depend on. Auth fails CLOSED.
"""
from __future__ import annotations

import logging
import os

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel

from agent.astro import accounts

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/auth", tags=["auth"])

_GOOGLE_METADATA = "https://accounts.google.com/.well-known/openid-configuration"


def _dev_login_enabled() -> bool:
    return os.environ.get("ASTRO_DEV_LOGIN", "0") == "1"


def _google_configured() -> bool:
    return bool(os.environ.get("GOOGLE_CLIENT_ID") and
                os.environ.get("GOOGLE_CLIENT_SECRET"))


# ---- Authlib OAuth client (lazy; tolerant of missing Google creds) ----------
_oauth = None


def _get_oauth():
    """Build the Authlib OAuth registry once, iff Google is configured. Import
    is lazy so the app (and dev-login) run without authlib/Google creds."""
    global _oauth
    if _oauth is not None:
        return _oauth
    if not _google_configured():
        return None
    from authlib.integrations.starlette_client import OAuth  # lazy import
    oauth = OAuth()
    oauth.register(
        name="google",
        client_id=os.environ["GOOGLE_CLIENT_ID"],
        client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
        server_metadata_url=_GOOGLE_METADATA,
        client_kwargs={"scope": "openid email profile"},
    )
    _oauth = oauth
    return _oauth


def _spa_redirect() -> str:
    """Where to send the browser after login completes (the SPA root)."""
    return os.environ.get("OAUTH_POST_LOGIN_REDIRECT", "/")


# ---- Dependencies ------------------------------------------------------------
def current_user(request: Request) -> str | None:
    """The logged-in user_id, or None when anonymous OR when the session is a GHOST.

    A ghost = a signed cookie carrying a user_id that no longer exists in the
    accounts DB (the DB was recreated after the cookie was issued -- a redeploy
    before the persistent volume existed, S177). It is treated as anonymous so
    /api/me reports authenticated:false and the SPA prompts a fresh login, instead
    of the paid endpoints later raising a FALSE "out of credits" 402 (a ghost has no
    credits row, so has_credits is False). S193 ghost-cookie fix.

    Never raises. A DB error fails OPEN (trusts the cookie) so a transient DB hiccup
    can never mass-log-out real users."""
    try:
        uid = request.session.get("user_id")
    except Exception:  # noqa: BLE001 -- no SessionMiddleware / bad cookie
        return None
    if not uid:
        return None
    try:
        if not accounts.user_exists(uid):
            return None   # ghost cookie -> anonymous (prompt a fresh login)
    except Exception:  # noqa: BLE001 -- DB hiccup: fail OPEN, never mass-logout
        return uid
    return uid


def require_user(request: Request) -> str:
    """Fail-closed guard for protected endpoints: 401 when not logged in or when the
    session is a ghost (S193). A ghost cookie is CLEARED here so the browser stops
    presenting it and the SPA's next /api/me sees anonymous -- the automatic
    equivalent of the old manual 'fresh login' workaround. A 401 (not a 402) is the
    correct signal: the problem is identity, not an exhausted credit balance."""
    uid = current_user(request)
    if not uid:
        try:
            request.session.clear()   # drop a stale/ghost cookie
        except Exception:  # noqa: BLE001 -- no SessionMiddleware
            pass
        raise HTTPException(status_code=401, detail="login required")
    return uid


# ---- Routes ------------------------------------------------------------------
@router.get("/login")
async def login(request: Request):
    """Begin the Google OIDC flow. 503 if Google is not configured (the UI
    should then offer the dev-login in dev, or a 'coming soon' in prod)."""
    oauth = _get_oauth()
    if oauth is None:
        raise HTTPException(status_code=503, detail="google login not configured")
    base = os.environ.get("OAUTH_REDIRECT_BASE")  # e.g. https://app.example.com
    redirect_uri = (base.rstrip("/") + "/api/auth/callback") if base else \
        str(request.url_for("auth_callback"))
    return await oauth.google.authorize_redirect(request, redirect_uri)


@router.get("/callback", name="auth_callback")
async def callback(request: Request):
    oauth = _get_oauth()
    if oauth is None:
        raise HTTPException(status_code=503, detail="google login not configured")
    try:
        token = await oauth.google.authorize_access_token(request)
    except Exception as exc:  # noqa: BLE001
        log.warning("oauth callback failed", exc_info=True)
        raise HTTPException(status_code=400, detail=f"login failed: {exc}")
    userinfo = token.get("userinfo") or {}
    sub = userinfo.get("sub")
    if not sub:
        raise HTTPException(status_code=400, detail="no subject in id_token")
    # S180 (owner-approved, disclosed in /privacy): retain the Google identity
    # (email, name, picture, locale) alongside the opaque subject. Fail-open:
    # a missing claim is simply stored as None.
    user_id = accounts.get_or_create_user(
        "google", sub, auth_kind="google",
        email=userinfo.get("email"),
        email_verified=userinfo.get("email_verified"),
        display_name=userinfo.get("name") or " ".join(
            x for x in (userinfo.get("given_name"), userinfo.get("family_name")) if x
        ) or None,
        picture_url=userinfo.get("picture"),
        locale=userinfo.get("locale"),
    )
    request.session["user_id"] = user_id
    return RedirectResponse(url=_spa_redirect(), status_code=302)


class DevLoginRequest(BaseModel):
    subject: str = "dev-user"   # which fake account to log into


@router.post("/dev")
def dev_login(req: DevLoginRequest, request: Request):
    """Dev-only: log into a fake account so the full credits/auth flow is
    testable without Google. 404 in production (ASTRO_DEV_LOGIN != 1)."""
    if not _dev_login_enabled():
        raise HTTPException(status_code=404, detail="not found")
    user_id = accounts.get_or_create_user("dev", req.subject, auth_kind="dev")
    request.session["user_id"] = user_id
    return {"authenticated": True, "user_id": user_id,
            "balance": accounts.get_balance(user_id)}


@router.post("/logout")
def logout(request: Request):
    try:
        request.session.clear()
    except Exception:  # noqa: BLE001
        pass
    return {"authenticated": False}


def auth_status(uid: str | None) -> dict:
    """Shape for /api/me: auth flag, config hints for the UI, and balance."""
    ident: dict = {}
    if uid:
        try:
            ident = accounts.get_identity(uid)
        except Exception:  # noqa: BLE001 -- identity must never break /api/me
            ident = {}
    return {
        "name": ident.get("display_name"),
        "email": ident.get("email"),
        "picture": ident.get("picture_url"),
        "authenticated": bool(uid),
        "user_id": uid,
        "google_enabled": _google_configured(),
        "dev_login_enabled": _dev_login_enabled(),
        "balance": accounts.get_balance(uid) if uid else None,
        "profile": accounts.get_profile(uid) if uid else None,
    }
