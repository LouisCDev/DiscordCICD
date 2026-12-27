"""Discord OAuth2 sign-in with a signed, HttpOnly session cookie."""

import asyncio
import logging
import secrets
import time
from urllib.parse import urlencode

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse

from .discord_api import DiscordError

log = logging.getLogger("api.auth")
router = APIRouter(prefix="/api/auth")

SESSION_COOKIE = "session"
STATE_COOKIE = "oauth_state"
SESSION_SECONDS = 8 * 3600
MAX_SESSION_GUILDS = 100  # keeps the cookie under the browser's 4 KB limit


def _cookie_options(request: Request) -> dict:
    secure = request.app.state.settings.public_url.startswith("https://")
    return {"httponly": True, "secure": secure, "samesite": "lax"}


def _redirect_uri(request: Request) -> str:
    return f"{request.app.state.settings.public_url}/api/auth/callback"


def create_session(secret: str, user: dict, guild_ids: list[str]) -> str:
    payload = {
        "sub": user["id"],
        "name": user.get("global_name") or user["username"],
        "guilds": guild_ids[:MAX_SESSION_GUILDS],
        "exp": int(time.time()) + SESSION_SECONDS,
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def current_session(request: Request) -> dict:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(401, "Not signed in")
    try:
        return jwt.decode(token, request.app.state.settings.session_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Session expired") from None


def require_same_origin(request: Request) -> None:
    """CSRF protection for state-changing requests."""
    origin = request.headers.get("origin")
    if request.headers.get("x-requested-with") != "panel" or (
        origin and origin != request.app.state.settings.public_url
    ):
        raise HTTPException(403, "Cross-site request blocked")


@router.get("/login")
def login(request: Request):
    state = secrets.token_urlsafe(24)
    query = urlencode(
        {
            "client_id": request.app.state.settings.client_id,
            "redirect_uri": _redirect_uri(request),
            "response_type": "code",
            "scope": "identify guilds",
            "state": state,
        }
    )
    response = RedirectResponse(f"https://discord.com/oauth2/authorize?{query}")
    response.set_cookie(STATE_COOKIE, state, max_age=600, **_cookie_options(request))
    return response


@router.get("/callback")
async def callback(request: Request, code: str = "", state: str = ""):
    settings = request.app.state.settings
    expected = request.cookies.get(STATE_COOKIE, "")
    if not code or not expected or not secrets.compare_digest(state, expected):
        return RedirectResponse(f"{settings.public_url}/?error=login_failed")

    api = request.app.state.discord
    try:
        token = await api.exchange_code(
            settings.client_id, settings.client_secret, code, _redirect_uri(request)
        )
        user = await api.user_get(token, "/users/@me")
        user_guilds = await api.user_get(token, "/users/@me/guilds")
    except DiscordError as error:
        log.warning("OAuth failed: %s %s", error.status, error.message)
        return RedirectResponse(f"{settings.public_url}/?error=login_failed")

    # Only remember servers the bot is in. Access is re-checked live on every request.
    records = await asyncio.to_thread(request.app.state.store.list_guilds)
    installed = {g["guild_id"] for g in records}
    shared = [g["id"] for g in user_guilds if g["id"] in installed]

    response = RedirectResponse(f"{settings.public_url}/")
    response.set_cookie(
        SESSION_COOKIE,
        create_session(settings.session_secret, user, shared),
        max_age=SESSION_SECONDS,
        **_cookie_options(request),
    )
    response.delete_cookie(STATE_COOKIE)
    return response


@router.post("/logout", status_code=204, dependencies=[Depends(require_same_origin)])
def logout(response: Response):
    response.delete_cookie(SESSION_COOKIE)
