"""API tests with a mocked DynamoDB (moto) and a fake Discord."""

import asyncio
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

from app.api import permissions as perms
from app.api.auth import SESSION_COOKIE, create_session
from app.api.discord_api import DiscordAPI, DiscordError
from app.api.main import create_app
from app.config import ApiSettings, StoreSettings
from app.create_tables import create_tables
from app.store import Store

GUILD, OWNER, MOD, TARGET, BOSS, BOT = (str(100000000000000000 + n) for n in range(6))
MOD_ROLE, HIGH_ROLE = "200000000000000001", "200000000000000002"
HEADERS = {"X-Requested-With": "panel", "Origin": "https://panel.test"}


def member(user_id, *roles):
    return {"user": {"id": user_id}, "roles": list(roles)}


class FakeDiscord:
    def __init__(self):
        mod_bits = perms.MANAGE_GUILD | perms.KICK_MEMBERS
        self.guild_data = {
            "id": GUILD,
            "owner_id": OWNER,
            "roles": [
                {"id": GUILD, "position": 0, "permissions": "0"},
                {"id": MOD_ROLE, "position": 1, "permissions": str(mod_bits)},
                {"id": HIGH_ROLE, "position": 2, "permissions": "0"},
            ],
        }
        self.members = {
            MOD: member(MOD, MOD_ROLE),
            TARGET: member(TARGET),
            BOSS: member(BOSS, HIGH_ROLE),
        }
        self.calls = []

    async def guild(self, guild_id, fresh=False):
        return self.guild_data if guild_id == GUILD else None

    async def member(self, guild_id, user_id, fresh=False):
        return self.members.get(user_id)

    async def moderate(self, action, guild_id, user_id, reason, minutes):
        self.calls.append((action, user_id))

    async def exchange_code(self, *args):
        if args[2] != "good":
            raise DiscordError(400, "bad code")
        return "token"

    async def user_get(self, token, path):
        if path == "/users/@me":
            return {"id": MOD, "username": "mod"}
        return [{"id": GUILD}, {"id": "999999999999999999"}]


@pytest.fixture
def env(monkeypatch):
    for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"):
        monkeypatch.setenv(name, "testing")
    with mock_aws():
        store_settings = StoreSettings("us-east-1", "events", "guilds", None, 30)
        create_tables(store_settings)
        store = Store(store_settings)
        store.put_guild(GUILD, "Test server", None)
        settings = ApiSettings("bot", BOT, "secret", "s" * 40, "https://panel.test")
        discord = FakeDiscord()
        client = TestClient(create_app(settings, store, discord), base_url="https://panel.test")
        yield client, store, discord, settings


def sign_in(client, settings, user_id):
    token = create_session(settings.session_secret, {"id": user_id, "username": "u"}, [GUILD])
    client.cookies.set(SESSION_COOKIE, token)


def act(client, event, action="kick", headers=HEADERS):
    return client.post(
        f"/api/guilds/{GUILD}/events/{event['event_id']}/actions",
        json={"action": action},
        headers=headers,
    )


def test_requires_sign_in(env):
    client, *_ = env
    assert client.get("/api/guilds").status_code == 401
    assert client.get(f"/api/guilds/{GUILD}/events").status_code == 401


def test_member_without_manage_server_cannot_view(env):
    client, _, _, settings = env
    sign_in(client, settings, TARGET)
    assert client.get("/api/guilds").json() == []
    assert client.get(f"/api/guilds/{GUILD}/events").status_code == 403


def test_moderator_sees_events_and_can_kick(env):
    client, store, discord, settings = env
    sign_in(client, settings, MOD)
    event = store.put_event(GUILD, TARGET, {"username": "t", "risk_score": 10})

    assert client.get("/api/guilds").json()[0]["actions"] == ["kick"]
    assert client.get(f"/api/guilds/{GUILD}/events").json()[0]["risk_score"] == 10
    response = act(client, event)
    assert response.status_code == 200
    assert response.json()["actions"][0]["action"] == "kick"
    assert discord.calls == [("kick", TARGET)]


@pytest.mark.parametrize(
    ("target", "action"),
    [(TARGET, "ban"), (BOSS, "kick"), (OWNER, "kick"), (MOD, "kick"), (BOT, "kick")],
)
def test_forbidden_actions_never_reach_discord(env, target, action):
    client, store, discord, settings = env
    sign_in(client, settings, MOD)
    event = store.put_event(GUILD, target, {})
    assert act(client, event, action).status_code == 403
    assert discord.calls == []


def test_cross_site_post_is_blocked(env):
    client, store, discord, settings = env
    sign_in(client, settings, MOD)
    event = store.put_event(GUILD, TARGET, {})
    assert act(client, event, headers={}).status_code == 403
    evil = {**HEADERS, "Origin": "https://evil.test"}
    assert act(client, event, headers=evil).status_code == 403
    assert discord.calls == []


def test_login_flow_checks_state_and_filters_servers(env):
    client, *_ = env
    start = client.get("/api/auth/login", follow_redirects=False)
    state = parse_qs(urlparse(start.headers["location"]).query)["state"][0]

    bad = client.get("/api/auth/callback?code=good&state=nope", follow_redirects=False)
    assert "error=login_failed" in bad.headers["location"]

    done = client.get(f"/api/auth/callback?code=good&state={state}", follow_redirects=False)
    assert done.headers["location"] == "https://panel.test/"
    assert client.get("/api/me").json()["id"] == MOD
    assert len(client.get("/api/guilds").json()) == 1


def test_discord_outage_is_not_shown_as_no_servers(env):
    client, _, discord, settings = env
    sign_in(client, settings, MOD)

    async def broken(*_args, **_kwargs):
        raise DiscordError(503, "Discord is unreachable")

    discord.guild = broken
    assert client.get("/api/guilds").status_code == 502


def test_network_failure_becomes_a_discord_error():
    def fail(request):
        raise httpx.ConnectTimeout("timed out", request=request)

    http = httpx.AsyncClient(base_url="https://discord.test", transport=httpx.MockTransport(fail))
    with pytest.raises(DiscordError) as caught:
        asyncio.run(DiscordAPI("bot", http).guild(GUILD))
    assert caught.value.status == 503


def test_stream_delivers_new_join(env, monkeypatch):
    client, store, _, settings = env
    monkeypatch.setattr("app.api.routes.STREAM_MAX_SECONDS", 0.2)
    monkeypatch.setattr("app.api.routes.STREAM_POLL_SECONDS", 0.05)
    sign_in(client, settings, MOD)
    event = store.put_event(GUILD, TARGET, {"username": "t"})
    body = client.get(
        f"/api/guilds/{GUILD}/stream",
        headers={"Last-Event-ID": f"{int(event['event_id'][:13]) - 1:013d}-{TARGET}"},
    ).text
    assert body.count(f"id: {event['event_id']}") == 1


def test_stream_keeps_up_with_a_raid(env):
    _, store, *_ = env
    for n in range(250):
        store.put_event(GUILD, str(300000000000000000 + n), {"username": "u" * 5000})
    assert len(store.events_after(GUILD, "0")) == 250  # more than one 1 MB DynamoDB page
