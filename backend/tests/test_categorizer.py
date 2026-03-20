import json
import pytest
from unittest.mock import MagicMock, patch
from capture.categorizer import categorize_braindump, build_categorization_prompt


class TestBuildCategorizationPrompt:
    def test_includes_raw_text(self):
        prompt = build_categorization_prompt("Get car inspection done", [])
        assert "Get car inspection done" in prompt

    def test_includes_existing_items_for_linking(self):
        existing = [
            {"itemId": "abc123", "title": "RBI Project", "type": "project"},
        ]
        prompt = build_categorization_prompt(
            "Look into S3 for my RBI project", existing
        )
        assert "abc123" in prompt
        assert "RBI Project" in prompt


class TestCategorizeBraindump:
    @patch("capture.categorizer.get_anthropic_client")
    def test_returns_structured_categorization(self, mock_get_client):
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client

        mock_response = MagicMock()
        mock_response.content = [
            MagicMock(
                text=json.dumps(
                    {
                        "type": "task",
                        "title": "Car Inspection",
                        "priority": "high",
                        "tags": ["personal", "car"],
                        "dueDate": None,
                        "relatedItems": [],
                        "suggestedActions": [],
                    }
                )
            )
        ]
        mock_client.messages.create.return_value = mock_response

        result = categorize_braindump("Get my car inspection done", [])

        assert result["type"] == "task"
        assert result["title"] == "Car Inspection"
        assert result["priority"] == "high"

    @patch("capture.categorizer.get_anthropic_client")
    def test_falls_back_on_invalid_json(self, mock_get_client):
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client

        mock_response = MagicMock()
        mock_response.content = [MagicMock(text="not json")]
        mock_client.messages.create.return_value = mock_response

        result = categorize_braindump("some thought", [])

        assert result["type"] == "task"
        assert result["title"] == "some thought"[:50]
        assert result["priority"] == "medium"
