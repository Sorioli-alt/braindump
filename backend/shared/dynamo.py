import os
from boto3.dynamodb.conditions import Key
from shared.models import BraindumpItem, VALID_TYPES


def get_table(dynamodb_resource=None):
    if dynamodb_resource is None:
        import boto3
        dynamodb_resource = boto3.resource("dynamodb")
    table_name = os.environ["TABLE_NAME"]
    if hasattr(dynamodb_resource, "Table"):
        return dynamodb_resource.Table(table_name)
    return dynamodb_resource


def put_item(table, item: BraindumpItem):
    table.put_item(Item=item.to_dynamo())


def get_items_by_user(table, user_id: str) -> list[BraindumpItem]:
    response = table.query(
        KeyConditionExpression=Key("PK").eq(f"USER#{user_id}")
        & Key("SK").begins_with("ITEM#"),
        ScanIndexForward=False,
    )
    return [BraindumpItem.from_dynamo(item) for item in response["Items"]]


def get_items_by_type(
    table, user_id: str, item_type: str, status: str = None
) -> list[BraindumpItem]:
    key_condition = Key("GSI1PK").eq(f"USER#{user_id}")
    if status:
        key_condition = key_condition & Key("GSI1SK").begins_with(
            f"TYPE#{item_type}#{status}"
        )
    else:
        key_condition = key_condition & Key("GSI1SK").begins_with(
            f"TYPE#{item_type}#"
        )
    response = table.query(
        IndexName="GSI1",
        KeyConditionExpression=key_condition,
        ScanIndexForward=False,
    )
    return [BraindumpItem.from_dynamo(item) for item in response["Items"]]


def update_item_status(table, user_id: str, sk: str, new_status: str, item_type: str):
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc).isoformat()
    new_gsi1sk = f"TYPE#{item_type}#{new_status}#{now}"

    table.update_item(
        Key={"PK": f"USER#{user_id}", "SK": sk},
        UpdateExpression="SET #s = :status, updatedAt = :now, GSI1SK = :gsi1sk",
        ExpressionAttributeNames={"#s": "status"},
        ExpressionAttributeValues={
            ":status": new_status,
            ":now": now,
            ":gsi1sk": new_gsi1sk,
        },
    )


def get_dashboard_counts(table, user_id: str) -> dict[str, int]:
    counts = {t: 0 for t in VALID_TYPES}
    for item_type in VALID_TYPES:
        response = table.query(
            IndexName="GSI1",
            KeyConditionExpression=Key("GSI1PK").eq(f"USER#{user_id}")
            & Key("GSI1SK").begins_with(f"TYPE#{item_type}#open"),
            Select="COUNT",
        )
        counts[item_type] = response["Count"]
    return counts
