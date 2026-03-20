import json
import os
import anthropic


def get_anthropic_client():
    return anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))


SYSTEM_PROMPT = """You are a personal assistant that categorizes braindump entries.
Given the user's raw thought, return ONLY valid JSON with these fields:
- type: one of "task", "learning", "idea", "habit", "project", "reminder"
- title: concise 3-5 word title
- priority: "high", "medium", or "low" based on urgency cues
- tags: list of relevant category strings
- dueDate: ISO date string if any time reference is mentioned, null otherwise
- relatedItems: list of itemId strings from the existing items that relate to this thought
- suggestedActions: list of action strings like "add_calendar_event", "web_search", "create_reminder"

Return ONLY the JSON object, no markdown fencing or explanation."""


def build_categorization_prompt(raw_text: str, existing_items: list[dict]) -> str:
    context = ""
    if existing_items:
        items_str = "\n".join(
            f"- {item['itemId']}: [{item['type']}] {item['title']}"
            for item in existing_items
        )
        context = f"\n\nExisting items for linking:\n{items_str}"

    return f"Raw input: \"{raw_text}\"{context}"


def categorize_braindump(raw_text: str, existing_items: list[dict]) -> dict:
    client = get_anthropic_client()
    user_prompt = build_categorization_prompt(raw_text, existing_items)

    try:
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=300,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_prompt}],
        )
        result = json.loads(response.content[0].text)
        required = {"type", "title", "priority", "tags", "relatedItems", "suggestedActions"}
        if not required.issubset(result.keys()):
            raise ValueError("Missing required fields")
        return result
    except (json.JSONDecodeError, ValueError, KeyError):
        return {
            "type": "task",
            "title": raw_text[:50],
            "priority": "medium",
            "tags": [],
            "dueDate": None,
            "relatedItems": [],
            "suggestedActions": [],
        }
