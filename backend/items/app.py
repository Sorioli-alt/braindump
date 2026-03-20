import json
from shared.dynamo import (
    get_table,
    get_items_by_user,
    get_items_by_type,
    get_dashboard_counts,
    update_item_status,
)


def handler(event, context):
    try:
        user_id = event["requestContext"]["authorizer"]["claims"]["sub"]
        table = get_table()
        method = event["httpMethod"]
        resource = event["resource"]

        if resource == "/dashboard" and method == "GET":
            return handle_dashboard(table, user_id)
        elif resource == "/items/{type}" and method == "GET":
            return handle_get_by_type(table, user_id, event)
        elif resource == "/items" and method == "GET":
            return handle_get_all(table, user_id)
        elif resource == "/items/{itemId}" and method == "PUT":
            return handle_update(table, user_id, event)
        else:
            return response(404, {"error": "Not found"})

    except Exception as e:
        return response(500, {"error": str(e)})


def handle_dashboard(table, user_id):
    counts = get_dashboard_counts(table, user_id)
    recent = get_items_by_user(table, user_id)
    return response(200, {
        "counts": counts,
        "recent": [item.to_api_response() for item in recent[:5]],
    })


def handle_get_all(table, user_id):
    items = get_items_by_user(table, user_id)
    return response(200, {
        "items": [item.to_api_response() for item in items],
    })


def handle_get_by_type(table, user_id, event):
    item_type = event["pathParameters"]["type"]
    query_params = event.get("queryStringParameters") or {}
    status = query_params.get("status")

    items = get_items_by_type(table, user_id, item_type, status=status)
    return response(200, {
        "items": [item.to_api_response() for item in items],
    })


def handle_update(table, user_id, event):
    body = json.loads(event.get("body", "{}"))
    item_id = event["pathParameters"]["itemId"]
    new_status = body.get("status")

    if not new_status:
        return response(400, {"error": "status is required"})

    items = get_items_by_user(table, user_id)
    target = next((i for i in items if i.item_id == item_id), None)
    if not target:
        return response(404, {"error": "Item not found"})

    update_item_status(table, user_id, target.sk, new_status, target.item_type)
    return response(200, {"message": f"Updated to {new_status}"})


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body),
    }
