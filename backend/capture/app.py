import json
from shared.dynamo import get_table, put_item, get_items_by_user
from shared.models import BraindumpItem
from capture.categorizer import categorize_braindump


def handler(event, context):
    try:
        body = json.loads(event.get("body", "{}"))
        raw_text = body.get("text", "").strip()

        if not raw_text:
            return response(400, {"error": "text is required"})

        user_id = event["requestContext"]["authorizer"]["claims"]["sub"]
        table = get_table()

        # Get recent items for context
        recent = get_items_by_user(table, user_id)
        existing_context = [
            {"itemId": i.item_id, "title": i.title, "type": i.item_type}
            for i in recent[:20]
        ]

        # Categorize with LLM
        categorization = categorize_braindump(raw_text, existing_context)

        # Create and store item
        item = BraindumpItem(
            user_id=user_id,
            raw_text=raw_text,
            item_type=categorization["type"],
            title=categorization["title"],
            priority=categorization["priority"],
            tags=categorization.get("tags", []),
            related_items=categorization.get("relatedItems", []),
            due_date=categorization.get("dueDate"),
            suggested_actions=categorization.get("suggestedActions", []),
        )
        put_item(table, item)

        return response(201, {
            "message": f"Got it — added '{item.title}' as a {item.item_type}.",
            "item": item.to_api_response(),
        })

    except Exception as e:
        return response(500, {"error": str(e)})


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body),
    }
