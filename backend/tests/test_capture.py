import json
import pytest
from unittest.mock import patch, MagicMock
from capture.app import handler


def make_event(body, user_id="user1"):
    return {
        "body": json.dumps(body),
        "requestContext": {
            "authorizer": {
                "claims": {"sub": user_id}
            }
        },
    }


class TestCaptureHandler:
    @patch("capture.app.categorize_braindump")
    @patch("capture.app.get_table")
    def test_captures_and_categorizes(self, mock_get_table, mock_categorize, dynamodb):
        mock_get_table.return_value = dynamodb
        mock_categorize.return_value = {
            "type": "task",
            "title": "Car Inspection",
            "priority": "high",
            "tags": ["personal"],
            "dueDate": None,
            "relatedItems": [],
            "suggestedActions": [],
        }

        event = make_event({"text": "Get car inspection done"})
        response = handler(event, None)

        assert response["statusCode"] == 201
        body = json.loads(response["body"])
        assert body["item"]["title"] == "Car Inspection"
        assert body["item"]["type"] == "task"
        assert body["message"].startswith("Got it")

    @patch("capture.app.get_table")
    def test_rejects_empty_text(self, mock_get_table, dynamodb):
        mock_get_table.return_value = dynamodb
        event = make_event({"text": ""})
        response = handler(event, None)
        assert response["statusCode"] == 400

    @patch("capture.app.get_table")
    def test_rejects_missing_text(self, mock_get_table, dynamodb):
        mock_get_table.return_value = dynamodb
        event = make_event({})
        response = handler(event, None)
        assert response["statusCode"] == 400
