"""Discord gateway bot: scores every new member and records the result."""

import asyncio
import logging
import math
import os
from datetime import UTC, datetime
from pathlib import Path

import discord
from discord.ext import tasks

from ..config import StoreSettings
from ..risk import BurstTracker, MemberFacts, assess
from ..store import Store
from .healthcheck import HEARTBEAT_FILE

log = logging.getLogger("bot")


def build_event(member: discord.Member, recent_joins: int) -> dict:
    joined_at = member.joined_at or datetime.now(UTC)
    score, level, reasons = assess(
        MemberFacts(
            username=member.name,
            display_name=member.display_name,
            created_at=member.created_at,
            joined_at=joined_at,
            has_avatar=member.avatar is not None,
            is_bot=member.bot,
            is_verified_bot=member.public_flags.verified_bot,
            is_flagged_spammer=member.public_flags.spammer,
            recent_joins=recent_joins,
        )
    )
    return {
        "username": member.name,
        "display_name": member.display_name,
        "avatar_url": member.display_avatar.url,
        "is_bot": member.bot,
        "account_created_at": member.created_at.isoformat(),
        "joined_at": joined_at.isoformat(),
        "risk_score": score,
        "risk_level": level,
        "reasons": reasons,
    }


class JoinWatchBot(discord.Client):
    def __init__(self, store: Store) -> None:
        intents = discord.Intents.none()
        intents.guilds = True
        intents.members = True  # privileged: enable it in the Discord developer portal
        super().__init__(intents=intents)
        self.store = store
        self.bursts = BurstTracker()

    async def setup_hook(self) -> None:
        self.heartbeat.start()

    @tasks.loop(seconds=15)
    async def heartbeat(self) -> None:
        connected = self.ws is not None and self.ws.open and math.isfinite(self.latency)
        if self.is_ready() and connected:
            Path(HEARTBEAT_FILE).touch()

    async def _save_guild(self, guild: discord.Guild) -> None:
        icon = guild.icon.url if guild.icon else None
        await asyncio.to_thread(self.store.put_guild, guild.id, guild.name, icon)

    async def on_ready(self) -> None:
        for guild in self.guilds:
            await self._save_guild(guild)
        # Forget servers that removed the bot while it was offline
        current = {str(g.id) for g in self.guilds}
        for record in await asyncio.to_thread(self.store.list_guilds):
            if record["guild_id"] not in current:
                await asyncio.to_thread(self.store.delete_guild, record["guild_id"])
        log.info("Ready as %s in %d server(s)", self.user, len(self.guilds))

    async def on_guild_join(self, guild: discord.Guild) -> None:
        await self._save_guild(guild)

    async def on_guild_update(self, _before: discord.Guild, after: discord.Guild) -> None:
        await self._save_guild(after)

    async def on_guild_remove(self, guild: discord.Guild) -> None:
        await asyncio.to_thread(self.store.delete_guild, guild.id)

    async def on_member_join(self, member: discord.Member) -> None:
        recent = self.bursts.record(member.guild.id, datetime.now(UTC))
        data = build_event(member, recent)
        await asyncio.to_thread(self.store.put_event, member.guild.id, member.id, data)
        log.info(
            "Join guild=%s user=%s risk=%s score=%d",
            member.guild.id, member.id, data["risk_level"], data["risk_score"],
        )


def main() -> None:
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
    token = os.environ.get("DISCORD_BOT_TOKEN", "")
    if not token:
        raise SystemExit("DISCORD_BOT_TOKEN is required")
    JoinWatchBot(Store(StoreSettings.from_env())).run(token, log_handler=None)


if __name__ == "__main__":
    main()
