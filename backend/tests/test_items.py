import json
import pytest
from unittest.mock import patch
from items.app import handler
from shared.dynamo import put_item
from shared.models import BraindumpItem


def make_item(user_id="user1", **kwargs):
    return BraindumpItem(user_id=user_id, raw_text="test", **kwargs)


def make_event(method, path, user_id="user1", path_params=None, query_params=None):
    return {
        "httpMethod": method,
        "resource": path,
        "pathParameters": path_params or {},
        "queryStringParameters": query_params or {},
        "requestContext": {
            "authorizer": {"claims": {"sub": user_id}}
        },
    }


class TestGetDashboard:
    @patch("items.app.get_table")
    def test_returns_counts(self, mock_get_table, dynamodb):
        mock_get_table.return_value = dynamodb
        put_item(dynamodb, make_item(item_type="task", title="T1"))
        put_item(dynamodb, make_item(item_type="task", title="T2"))
        put_item(dynamodb, make_item(item_type="learning", title="L1"))

        event = make_event("GET", "/dashboard")
        response = handler(event, None)

        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["counts"]["task"] == 2
        assert body["counts"]["learning"] == 1


class TestGetItemsByType:
    @patch("items.app.get_table")
    def test_returns_items_of_type(self, mock_get_table, dynamodb):
        mock_get_table.return_value = dynamodb
        put_item(dynamodb, make_item(item_type="task", title="Task 1"))
        put_item(dynamodb, make_item(item_type="learning", title="Learn 1"))

        event = make_event("GET", "/items/{type}", path_params={"type": "task"})
        response = handler(event, None)

        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert len(body["items"]) == 1
        assert body["items"][0]["type"] == "task"

    @patch("items.app.get_table")
    def test_filters_by_status(self, mock_get_table, dynamodb):
        mock_get_table.return_value = dynamodb
        put_item(dynamodb, make_item(item_type="task", title="Open", status="open"))
        put_item(dynamodb, make_item(item_type="task", title="Done", status="completed"))

        event = make_event(
            "GET", "/items/{type}",
            path_params={"type": "task"},
            query_params={"status": "open"},
        )
        response = handler(event, None)

        body = json.loads(response["body"])
        assert len(body["items"]) == 1
        assert body["items"][0]["title"] == "Open"


class TestUpdateItem:
    @patch("items.app.get_table")
    def test_updates_item_status(self, mock_get_table, dynamodb):
        mock_get_table.return_value = dynamodb
        item = make_item(title="My Task")
        put_item(dynamodb, item)

        event = make_event(
            "PUT", "/items/{itemId}",
            path_params={"itemId": item.item_id},
        )
        event["body"] = json.dumps({"status": "completed"})
        response = handler(event, None)

        assert response["statusCode"] == 200
