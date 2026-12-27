"""DynamoDB access shared by the bot and the API. Calls are blocking."""

import time
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key

from .config import StoreSettings


def _plain(value):
    """Turn DynamoDB Decimals back into ints so the result is JSON serialisable."""
    if isinstance(value, Decimal):
        return int(value)
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return value


def make_event_id(user_id: int | str, epoch_ms: int) -> str:
    # Sorts by time, which the live stream relies on
    return f"{epoch_ms:013d}-{user_id}"


class Store:
    def __init__(self, settings: StoreSettings) -> None:
        self.settings = settings
        db = boto3.resource(
            "dynamodb", region_name=settings.region, endpoint_url=settings.endpoint_url
        )
        self.events = db.Table(settings.events_table)
        self.guilds = db.Table(settings.guilds_table)

    # Servers the bot is installed in

    def put_guild(self, guild_id: int | str, name: str, icon_url: str | None) -> None:
        self.guilds.put_item(Item={"guild_id": str(guild_id), "name": name, "icon_url": icon_url})

    def delete_guild(self, guild_id: int | str) -> None:
        self.guilds.delete_item(Key={"guild_id": str(guild_id)})

    def list_guilds(self) -> list[dict]:
        items, kwargs = [], {}
        while True:
            page = self.guilds.scan(**kwargs)
            items += page["Items"]
            if "LastEvaluatedKey" not in page:
                return _plain(items)
            kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]

    # Join events

    def put_event(self, guild_id: int | str, user_id: int | str, data: dict) -> dict:
        now = time.time()
        item = {
            **data,
            "guild_id": str(guild_id),
            "user_id": str(user_id),
            "event_id": make_event_id(user_id, int(now * 1000)),
            "actions": [],
            "expires_at": int(now) + self.settings.retention_days * 86400,
        }
        self.events.put_item(Item=item)
        return item

    def get_event(self, guild_id: str, event_id: str) -> dict | None:
        result = self.events.get_item(Key={"guild_id": guild_id, "event_id": event_id})
        item = result.get("Item")
        return _plain(item) if item else None

    def list_events(self, guild_id: str, limit: int = 50, before: str | None = None) -> list[dict]:
        """Newest first. `before` is the event_id of the oldest event already seen."""
        condition = Key("guild_id").eq(guild_id)
        if before:
            condition &= Key("event_id").lt(before)
        result = self.events.query(
            KeyConditionExpression=condition, ScanIndexForward=False, Limit=limit
        )
        return _plain(result["Items"])

    def events_after(self, guild_id: str, after: str) -> list[dict]:
        """Oldest first, strictly newer than `after`.

        Reads every page: a capped query would stall the live stream during a raid.
        """
        kwargs = {
            "KeyConditionExpression": Key("guild_id").eq(guild_id) & Key("event_id").gt(after)
        }
        items = []
        while True:
            page = self.events.query(**kwargs)
            items += page["Items"]
            if "LastEvaluatedKey" not in page:
                return _plain(items)
            kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]

    def add_action(self, guild_id: str, event_id: str, action: dict) -> dict:
        result = self.events.update_item(
            Key={"guild_id": guild_id, "event_id": event_id},
            UpdateExpression="SET actions = list_append(actions, :a)",
            ExpressionAttributeValues={":a": [action]},
            ConditionExpression="attribute_exists(event_id)",
            ReturnValues="ALL_NEW",
        )
        return _plain(result["Attributes"])
