import pytest
from shared.dynamo import put_item, get_items_by_user, get_items_by_type, update_item_status, get_dashboard_counts
from shared.models import BraindumpItem


def make_item(user_id="user1", raw_text="test item", item_type="task", **kwargs):
    return BraindumpItem(user_id=user_id, raw_text=raw_text, item_type=item_type, **kwargs)


class TestPutItem:
    def test_stores_and_retrieves_item(self, dynamodb):
        item = make_item(title="Test Task")
        put_item(dynamodb, item)
        items = get_items_by_user(dynamodb, "user1")
        assert len(items) == 1
        assert items[0].title == "Test Task"
        assert items[0].item_type == "task"


class TestGetItemsByType:
    def test_filters_by_type(self, dynamodb):
        put_item(dynamodb, make_item(item_type="task", title="Task 1"))
        put_item(dynamodb, make_item(item_type="learning", title="Learn 1"))
        put_item(dynamodb, make_item(item_type="task", title="Task 2"))
        tasks = get_items_by_type(dynamodb, "user1", "task")
        assert len(tasks) == 2
        assert all(i.item_type == "task" for i in tasks)

    def test_filters_by_type_and_status(self, dynamodb):
        item1 = make_item(item_type="task", title="Open Task")
        put_item(dynamodb, item1)
        item2 = make_item(item_type="task", title="Done Task", status="completed")
        put_item(dynamodb, item2)
        open_tasks = get_items_by_type(dynamodb, "user1", "task", status="open")
        assert len(open_tasks) == 1
        assert open_tasks[0].title == "Open Task"


class TestUpdateItemStatus:
    def test_updates_status(self, dynamodb):
        item = make_item(title="My Task")
        put_item(dynamodb, item)
        update_item_status(dynamodb, "user1", item.sk, "completed", "task")
        items = get_items_by_user(dynamodb, "user1")
        assert items[0].status == "completed"


class TestGetDashboardCounts:
    def test_returns_counts_by_type(self, dynamodb):
        put_item(dynamodb, make_item(item_type="task"))
        put_item(dynamodb, make_item(item_type="task"))
        put_item(dynamodb, make_item(item_type="learning"))
        put_item(dynamodb, make_item(item_type="idea"))
        counts = get_dashboard_counts(dynamodb, "user1")
        assert counts["task"] == 2
        assert counts["learning"] == 1
        assert counts["idea"] == 1
        assert counts["habit"] == 0
