"""Create the tables for LOCAL development. In AWS, Terraform creates them."""

import boto3

from .config import StoreSettings


def create_tables(settings: StoreSettings) -> None:
    client = boto3.client(
        "dynamodb", region_name=settings.region, endpoint_url=settings.endpoint_url
    )
    existing = set(client.list_tables()["TableNames"])
    for name, keys in (
        (settings.events_table, ["guild_id", "event_id"]),
        (settings.guilds_table, ["guild_id"]),
    ):
        if name in existing:
            continue
        client.create_table(
            TableName=name,
            BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[{"AttributeName": k, "AttributeType": "S"} for k in keys],
            KeySchema=[
                {"AttributeName": k, "KeyType": kind}
                for k, kind in zip(keys, ["HASH", "RANGE"], strict=False)
            ],
        )


if __name__ == "__main__":
    settings = StoreSettings.from_env()
    if not settings.endpoint_url:
        raise SystemExit("Refusing to run without DYNAMODB_ENDPOINT (local development only)")
    create_tables(settings)
