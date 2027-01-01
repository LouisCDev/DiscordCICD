"""Small Discord REST client used by the API."""

import asyncio
import time
from datetime import UTC, datetime, timedelta
from urllib.parse import quote

import httpx

BASE = "https://discord.com/api/v10"
CACHE_SECONDS = 30


class DiscordError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


class DiscordAPI:
    def __init__(self, bot_token: str, client: httpx.AsyncClient | None = None) -> None:
        self.http = client or httpx.AsyncClient(base_url=BASE, timeout=10)
        self._bot_auth = {"Authorization": f"Bot {bot_token}"}
        self._cache: dict[str, tuple[float, dict | None]] = {}

    async def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        response = await self._send(method, path, **kwargs)
        if response.status_code == 429:
            wait = float(response.json().get("retry_after", 1))
            if wait <= 5:
                await asyncio.sleep(wait)
                response = await self._send(method, path, **kwargs)
        if response.is_error:
            try:
                message = response.json().get("message", "Discord request failed")
            except ValueError:
                message = "Discord request failed"
            raise DiscordError(response.status_code, message)
        return response

    async def _send(self, method: str, path: str, **kwargs) -> httpx.Response:
        try:
            return await self.http.request(method, path, **kwargs)
        except httpx.HTTPError as error:  # timeouts, DNS and connection failures
            raise DiscordError(503, f"Discord is unreachable ({type(error).__name__})") from error

    async def _cached_get(self, path: str, fresh: bool) -> dict | None:
        now = time.monotonic()
        hit = self._cache.get(path)
        if hit and not fresh and now - hit[0] < CACHE_SECONDS:
            return hit[1]
        try:
            value = (await self._request("GET", path, headers=self._bot_auth)).json()
        except DiscordError as error:
            if error.status not in (403, 404):  # unknown, or the bot is not in the server
                raise
            value = None
        if len(self._cache) > 5000:
            self._cache.clear()
        self._cache[path] = (now, value)
        return value

    async def guild(self, guild_id: str, fresh: bool = False) -> dict | None:
        return await self._cached_get(f"/guilds/{guild_id}", fresh)

    async def member(self, guild_id: str, user_id: str, fresh: bool = False) -> dict | None:
        return await self._cached_get(f"/guilds/{guild_id}/members/{user_id}", fresh)

    # Sign-in

    async def exchange_code(self, client_id: str, secret: str, code: str, redirect: str) -> str:
        response = await self._request(
            "POST",
            "/oauth2/token",
            data={"grant_type": "authorization_code", "code": code, "redirect_uri": redirect},
            auth=(client_id, secret),
        )
        return response.json()["access_token"]

    async def user_get(self, access_token: str, path: str):
        headers = {"Authorization": f"Bearer {access_token}"}
        return (await self._request("GET", path, headers=headers)).json()

    # Moderation

    def _audit_headers(self, reason: str) -> dict:
        return {**self._bot_auth, "X-Audit-Log-Reason": quote(reason[:400], safe=" ")}

    async def moderate(
        self, action: str, guild_id: str, user_id: str, reason: str, minutes: int
    ) -> None:
        headers = self._audit_headers(reason)
        member = f"/guilds/{guild_id}/members/{user_id}"
        if action == "kick":
            await self._request("DELETE", member, headers=headers)
        elif action == "ban":
            await self._request(
                "PUT", f"/guilds/{guild_id}/bans/{user_id}",
                headers=headers, json={"delete_message_seconds": 0},
            )
        elif action == "timeout":
            until = (datetime.now(UTC) + timedelta(minutes=minutes)).isoformat()
            await self._request(
                "PATCH", member, headers=headers, json={"communication_disabled_until": until}
            )
        else:
            raise ValueError(f"Unknown action {action}")
        self._cache.pop(member, None)
