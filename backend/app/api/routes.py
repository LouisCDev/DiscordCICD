import asyncio
import json
import logging
import time
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ..store import make_event_id
from .auth import current_session, require_same_origin
from .discord_api import DiscordError
from .permissions import Denied, allowed_actions, can_view, check_action

log = logging.getLogger("api")
router = APIRouter(prefix="/api")

GuildId = Path(pattern=r"^\d{15,21}$")
EVENT_ID = r"^\d{13}-\d{15,21}$"

STREAM_POLL_SECONDS = 2
STREAM_HEARTBEAT_SECONDS = 10
STREAM_MAX_SECONDS = 300  # the browser reconnects automatically
STREAM_OVERLAP_MS = 10_000  # re-read a little to catch writes that landed out of order

# Invite permissions: view channels, kick, ban, timeout
BOT_PERMISSIONS = (1 << 10) | (1 << 1) | (1 << 2) | (1 << 40)


class ActionRequest(BaseModel):
    action: Literal["kick", "ban", "timeout"]
    reason: str = Field(default="", max_length=300)
    duration_minutes: int = Field(default=60, ge=1, le=40320)  # Discord allows 28 days


async def authorize(request: Request, guild_id: str, user_id: str, fresh: bool = False):
    """Return (guild, member) if the user may view this server right now."""
    api = request.app.state.discord
    guild = await api.guild(guild_id, fresh)
    member = await api.member(guild_id, user_id, fresh) if guild else None
    if not guild or not member or not can_view(guild, member):
        raise HTTPException(403, "You do not have access to this server")
    return guild, member


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/config")
def config(request: Request):
    client_id = request.app.state.settings.client_id
    return {
        "invite_url": "https://discord.com/oauth2/authorize"
        f"?client_id={client_id}&scope=bot&permissions={BOT_PERMISSIONS}"
    }


@router.get("/me")
def me(session: dict = Depends(current_session)):
    return {"id": session["sub"], "name": session["name"]}


@router.get("/guilds")
async def guilds(request: Request, session: dict = Depends(current_session)):
    records = await asyncio.to_thread(request.app.state.store.list_guilds)
    result, failure = [], None
    for record in records:
        if record["guild_id"] not in session["guilds"]:
            continue
        try:
            guild, member = await authorize(request, record["guild_id"], session["sub"])
        except HTTPException:
            continue
        except DiscordError as error:
            failure = error
            continue
        result.append(
            {
                "id": record["guild_id"],
                "name": record["name"],
                "icon_url": record.get("icon_url"),
                "actions": allowed_actions(guild, member),
            }
        )
    if failure and not result:
        raise failure  # an outage must not look like "you have no servers"
    return sorted(result, key=lambda g: g["name"].lower())


@router.get("/guilds/{guild_id}/events")
async def events(
    request: Request,
    guild_id: str = GuildId,
    before: str | None = Query(None, pattern=EVENT_ID),
    session: dict = Depends(current_session),
):
    await authorize(request, guild_id, session["sub"])
    return await asyncio.to_thread(request.app.state.store.list_events, guild_id, 50, before)


@router.get("/guilds/{guild_id}/stream")
async def stream(
    request: Request, guild_id: str = GuildId, session: dict = Depends(current_session)
):
    """Server-sent events: one `join` message per new member."""
    await authorize(request, guild_id, session["sub"])
    store = request.app.state.store

    async def generate():
        started = time.monotonic()
        started_ms = int(time.time() * 1000)
        # On reconnect the browser sends the last id it received
        last = request.headers.get("last-event-id", "")
        newest_ms = int(last[:13]) if last[:13].isdigit() else started_ms
        sent: set[str] = {last}
        last_write = time.monotonic()
        yield "retry: 3000\n\n"

        while time.monotonic() - started < STREAM_MAX_SECONDS:
            if session["exp"] <= time.time() or await request.is_disconnected():
                return
            try:
                await authorize(request, guild_id, session["sub"])  # catches revoked access
            except (HTTPException, DiscordError):
                return
            cursor = make_event_id(0, max(0, newest_ms - STREAM_OVERLAP_MS))
            for item in await asyncio.to_thread(store.events_after, guild_id, cursor):
                event_id = item["event_id"]
                if event_id in sent:
                    continue
                sent.add(event_id)
                newest_ms = max(newest_ms, int(event_id[:13]))
                yield f"id: {event_id}\nevent: join\ndata: {json.dumps(item)}\n\n"
                last_write = time.monotonic()
            if time.monotonic() - last_write >= STREAM_HEARTBEAT_SECONDS:
                yield ": keep-alive\n\n"
                last_write = time.monotonic()
            await asyncio.sleep(STREAM_POLL_SECONDS)

    return StreamingResponse(
        generate(), media_type="text/event-stream", headers={"Cache-Control": "no-store"}
    )


@router.post(
    "/guilds/{guild_id}/events/{event_id}/actions",
    dependencies=[Depends(require_same_origin)],
)
async def act(
    body: ActionRequest,
    request: Request,
    guild_id: str = GuildId,
    event_id: str = Path(pattern=EVENT_ID),
    session: dict = Depends(current_session),
):
    store, api = request.app.state.store, request.app.state.discord
    # fresh=True: never moderate on the strength of cached permissions
    guild, actor = await authorize(request, guild_id, session["sub"], fresh=True)
    event = await asyncio.to_thread(store.get_event, guild_id, event_id)
    if not event:
        raise HTTPException(404, "Event not found")
    target_id = event["user_id"]
    target = await api.member(guild_id, target_id, fresh=True)
    try:
        check_action(
            body.action, guild, actor, target_id, target, request.app.state.settings.client_id
        )
    except Denied as error:
        raise HTTPException(403, str(error)) from None

    reason = f"{body.reason or 'No reason given'} (by {session['name']} {session['sub']} via panel)"
    try:
        await api.moderate(body.action, guild_id, target_id, reason, body.duration_minutes)
    except DiscordError as error:
        hint = " Check that the bot's role is above this member's role."
        raise HTTPException(
            502, f"Discord refused: {error.message}.{hint if error.status == 403 else ''}"
        ) from None

    log.info(
        "Moderation action=%s guild=%s target=%s actor=%s",
        body.action, guild_id, target_id, session["sub"],
    )
    record = {
        "action": body.action,
        "by_id": session["sub"],
        "by_name": session["name"],
        "reason": body.reason,
        "at": datetime.now(UTC).isoformat(),
    }
    return await asyncio.to_thread(store.add_action, guild_id, event_id, record)

