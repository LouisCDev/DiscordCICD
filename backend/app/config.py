import os
from dataclasses import dataclass


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Environment variable {name} is required")
    return value


@dataclass(frozen=True)
class StoreSettings:
    region: str
    events_table: str
    guilds_table: str
    endpoint_url: str | None
    retention_days: int

    @classmethod
    def from_env(cls) -> "StoreSettings":
        return cls(
            region=os.environ.get("AWS_REGION", "us-east-1"),
            events_table=_required("EVENTS_TABLE"),
            guilds_table=_required("GUILDS_TABLE"),
            endpoint_url=os.environ.get("DYNAMODB_ENDPOINT") or None,
            retention_days=int(os.environ.get("RETENTION_DAYS", "30")),
        )


@dataclass(frozen=True)
class ApiSettings:
    bot_token: str
    client_id: str
    client_secret: str
    session_secret: str
    public_url: str

    @classmethod
    def from_env(cls) -> "ApiSettings":
        secret = _required("SESSION_SECRET")
        if len(secret) < 32:
            raise RuntimeError("SESSION_SECRET must be at least 32 characters")
        return cls(
            bot_token=_required("DISCORD_BOT_TOKEN"),
            client_id=_required("DISCORD_CLIENT_ID"),
            client_secret=_required("DISCORD_CLIENT_SECRET"),
            session_secret=secret,
            public_url=_required("PUBLIC_URL").rstrip("/"),
        )
