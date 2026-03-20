from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Optional
import uuid


VALID_TYPES = {"task", "learning", "idea", "habit", "project", "reminder"}
VALID_STATUSES = {"open", "in_progress", "completed", "archived"}
VALID_PRIORITIES = {"high", "medium", "low"}


@dataclass
class BraindumpItem:
    user_id: str
    raw_text: str
    item_type: str = "task"
    title: str = ""
    status: str = "open"
    priority: str = "medium"
    tags: list[str] = field(default_factory=list)
    related_items: list[str] = field(default_factory=list)
    due_date: Optional[str] = None
    suggested_actions: list[str] = field(default_factory=list)
    last_nudged_at: Optional[str] = None
    item_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    updated_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def __post_init__(self):
        if self.item_type not in VALID_TYPES:
            raise ValueError(f"Invalid type: {self.item_type}")
        if self.status not in VALID_STATUSES:
            raise ValueError(f"Invalid status: {self.status}")
        if self.priority not in VALID_PRIORITIES:
            raise ValueError(f"Invalid priority: {self.priority}")

    @property
    def pk(self) -> str:
        return f"USER#{self.user_id}"

    @property
    def sk(self) -> str:
        return f"ITEM#{self.created_at}#{self.item_id}"

    @property
    def gsi1pk(self) -> str:
        return f"USER#{self.user_id}"

    @property
    def gsi1sk(self) -> str:
        return f"TYPE#{self.item_type}#{self.status}#{self.created_at}"

    @property
    def gsi2pk(self) -> str:
        return f"USER#{self.user_id}"

    @property
    def gsi2sk(self) -> str:
        return f"DUE#{self.due_date or '9999-12-31'}"

    def to_dynamo(self) -> dict:
        item = {
            "PK": self.pk,
            "SK": self.sk,
            "GSI1PK": self.gsi1pk,
            "GSI1SK": self.gsi1sk,
            "GSI2PK": self.gsi2pk,
            "GSI2SK": self.gsi2sk,
            "itemId": self.item_id,
            "userId": self.user_id,
            "rawText": self.raw_text,
            "type": self.item_type,
            "title": self.title,
            "status": self.status,
            "priority": self.priority,
            "tags": self.tags,
            "relatedItems": self.related_items,
            "suggestedActions": self.suggested_actions,
            "createdAt": self.created_at,
            "updatedAt": self.updated_at,
        }
        if self.due_date:
            item["dueDate"] = self.due_date
        if self.last_nudged_at:
            item["lastNudgedAt"] = self.last_nudged_at
        return item

    @classmethod
    def from_dynamo(cls, item: dict) -> "BraindumpItem":
        return cls(
            user_id=item["userId"],
            raw_text=item["rawText"],
            item_type=item["type"],
            title=item.get("title", ""),
            status=item["status"],
            priority=item["priority"],
            tags=item.get("tags", []),
            related_items=item.get("relatedItems", []),
            due_date=item.get("dueDate"),
            suggested_actions=item.get("suggestedActions", []),
            last_nudged_at=item.get("lastNudgedAt"),
            item_id=item["itemId"],
            created_at=item["createdAt"],
            updated_at=item["updatedAt"],
        )

    def to_api_response(self) -> dict:
        result = {
            "itemId": self.item_id,
            "rawText": self.raw_text,
            "type": self.item_type,
            "title": self.title,
            "status": self.status,
            "priority": self.priority,
            "tags": self.tags,
            "relatedItems": self.related_items,
            "suggestedActions": self.suggested_actions,
            "createdAt": self.created_at,
            "updatedAt": self.updated_at,
        }
        if self.due_date:
            result["dueDate"] = self.due_date
        return result
