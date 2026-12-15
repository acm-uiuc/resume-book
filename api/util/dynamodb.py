"""Read event attendance from the core API's DynamoDB tables.

These tables are owned by the core repo (acm-uiuc/core); resume book only reads them.
If core renames a table, the index, or changes the RSVP key format, update this file.
Reference: core/src/api/routes/rsvp.ts and core/terraform/modules/dynamo/main.tf
"""

import boto3
from boto3.dynamodb.conditions import Key
from botocore.config import Config

# Core's tables live in us-east-2, while resume book runs in us-east-1.
dynamodb = boto3.resource(
    "dynamodb",
    region_name="us-east-2",
    config=Config(
        use_dualstack_endpoint=True,
        connect_timeout=2,
        read_timeout=3,
        retries={"max_attempts": 2, "mode": "standard"},
    ),
)

RSVP_TABLE = "infra-core-api-events-rsvp"
RSVP_USER_INDEX = "UserIdIndex"

rsvp_table = dynamodb.Table(RSVP_TABLE)


def get_user_rsvps(username):
    """Return every row in the RSVP table for this user."""
    query_args = {
        "IndexName": RSVP_USER_INDEX,
        "KeyConditionExpression": Key("userId").eq(username),
    }
    response = rsvp_table.query(**query_args)
    items = response["Items"]
    # Keep querying if DynamoDB stopped early (1 MB page limit).
    while "LastEvaluatedKey" in response:
        response = rsvp_table.query(
            **query_args, ExclusiveStartKey=response["LastEvaluatedKey"]
        )
        items.extend(response["Items"])
    return items


def get_attended_event_ids(items):
    """Keep checked-in RSVP rows and return their unique event IDs, in order."""
    event_ids = []
    for item in items:
        parts = item.get("partitionKey", "").split("#", 2)
        if (
            len(parts) == 3
            and parts[0] == "RSVP"
            and item.get("checkedIn")
            and parts[1] not in event_ids
        ):
            event_ids.append(parts[1])
    return event_ids


def get_attended_events(username):
    """Event IDs the user checked in to. Event names will come from the RSVP row once core adds that field."""
    return get_attended_event_ids(get_user_rsvps(username))
