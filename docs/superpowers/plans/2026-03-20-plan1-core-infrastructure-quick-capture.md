# Plan 1: Core Infrastructure + Quick Capture — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a working BrainDump app where users can sign in, type a thought, have it categorized by an LLM, and view their items by category — accessible from any device.

**Architecture:** React SPA on S3/CloudFront talks to API Gateway + Cognito. Capture Lambda receives raw text, calls Claude Haiku for categorization, stores enriched items in DynamoDB. A separate Items Lambda handles reads (dashboard counts, category lists). Infrastructure defined with AWS SAM.

**Tech Stack:** React 18, TypeScript, Vite, TailwindCSS, Python 3.12 (Lambda), AWS SAM, DynamoDB, Cognito, API Gateway, Anthropic Python SDK

**Spec:** `docs/superpowers/specs/2026-03-20-braindump-app-design.md`

**Out of Scope (deferred to later plans):**
- Chat/Review mode (split view UI + Chat Lambda + conversation history)
- Integrations (Outlook, Google Calendar, OneNote, Web Search)
- Notifications (push, email, SMS)
- Follow-up Nudger (scheduled Lambda)
- User Preferences data model and settings UI

---

## File Structure

```
TaskTracker/
├── frontend/
│   ├── package.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   ├── postcss.config.js
│   ├── index.html
│   ├── src/
│   │   ├── main.tsx                  # App entry point
│   │   ├── App.tsx                   # Router + auth provider
│   │   ├── api/
│   │   │   └── client.ts            # API client (fetch wrapper with Cognito tokens)
│   │   ├── auth/
│   │   │   ├── AuthProvider.tsx      # Cognito auth context
│   │   │   ├── LoginPage.tsx         # Sign in / sign up
│   │   │   └── ProtectedRoute.tsx    # Route guard
│   │   ├── pages/
│   │   │   ├── Dashboard.tsx         # Capture-first home screen
│   │   │   └── CategoryView.tsx      # Card list with quick actions
│   │   ├── components/
│   │   │   ├── CaptureInput.tsx      # "What's on your mind?" input
│   │   │   ├── CategoryTiles.tsx     # Colored count tiles
│   │   │   ├── ItemCard.tsx          # Individual braindump card
│   │   │   └── FilterChips.tsx       # Filter chips for category view
│   │   └── styles/
│   │       └── index.css             # Tailwind imports + dark theme
├── backend/
│   ├── template.yaml                 # SAM template (all AWS resources)
│   ├── samconfig.toml                # SAM deploy config
│   ├── requirements.txt              # Shared Python deps
│   ├── capture/
│   │   ├── app.py                    # Capture Lambda handler
│   │   ├── categorizer.py            # LLM categorization logic
│   │   └── requirements.txt          # Lambda-specific deps
│   ├── items/
│   │   ├── app.py                    # Items Lambda handler (get, list, update, delete)
│   │   └── requirements.txt
│   ├── shared/
│   │   ├── __init__.py
│   │   ├── dynamo.py                 # DynamoDB helpers (put, query, update)
│   │   └── models.py                 # Data models (BraindumpItem, UserProfile)
│   └── tests/
│       ├── conftest.py               # Shared fixtures (moto DynamoDB, etc.)
│       ├── test_capture.py           # Capture Lambda tests
│       ├── test_items.py             # Items Lambda tests
│       ├── test_categorizer.py       # LLM categorization tests
│       └── test_dynamo.py            # DynamoDB helper tests
└── docs/
    └── superpowers/
        ├── specs/
        │   └── 2026-03-20-braindump-app-design.md
        └── plans/
            └── 2026-03-20-plan1-core-infrastructure-quick-capture.md
```

---

## Task 1: Project Scaffolding + SAM Template

**Files:**
- Create: `backend/template.yaml`
- Create: `backend/samconfig.toml`
- Create: `backend/requirements.txt`
- Create: `backend/capture/requirements.txt`
- Create: `backend/items/requirements.txt`

- [ ] **Step 1: Create backend directory structure**

```bash
mkdir -p backend/capture backend/items backend/shared backend/tests
```

- [ ] **Step 2: Create shared requirements.txt**

Create `backend/requirements.txt`:
```
boto3>=1.34.0
anthropic>=0.42.0
pytest>=8.0.0
moto[dynamodb]>=5.0.0
```

- [ ] **Step 3: Create capture Lambda requirements.txt**

Create `backend/capture/requirements.txt`:
```
anthropic>=0.42.0
```

- [ ] **Step 4: Create items Lambda requirements.txt**

Create `backend/items/requirements.txt`:
```
# No additional deps beyond shared layer
```

- [ ] **Step 4b: Create shared layer requirements.txt**

Create `backend/shared/requirements.txt`:
```
boto3>=1.34.0
```

Note: SAM's python build method requires a `requirements.txt` in the layer source directory. The shared layer code must be structured so it ends up under `python/shared/` in the zip artifact — SAM handles this automatically with `BuildMethod: python3.12`.

- [ ] **Step 5: Create SAM template**

Create `backend/template.yaml`:
```yaml
AWSTemplateFormatVersion: '2010-09-09'
Transform: AWS::Serverless-2016-10-31
Description: BrainDump App - Core Infrastructure

Globals:
  Function:
    Runtime: python3.12
    Timeout: 30
    MemorySize: 256
    Environment:
      Variables:
        TABLE_NAME: !Ref BrainDumpTable
        ANTHROPIC_API_KEY: '{{resolve:ssm:/braindump/anthropic-api-key}}'

Parameters:
  Stage:
    Type: String
    Default: dev

Resources:
  # --- Cognito ---
  UserPool:
    Type: AWS::Cognito::UserPool
    Properties:
      UserPoolName: !Sub braindump-users-${Stage}
      AutoVerifiedAttributes:
        - email
      UsernameAttributes:
        - email
      Policies:
        PasswordPolicy:
          MinimumLength: 8
          RequireLowercase: true
          RequireNumbers: true
          RequireSymbols: false
          RequireUppercase: true
      Schema:
        - Name: email
          Required: true
          Mutable: true

  UserPoolClient:
    Type: AWS::Cognito::UserPoolClient
    Properties:
      ClientName: !Sub braindump-web-${Stage}
      UserPoolId: !Ref UserPool
      ExplicitAuthFlows:
        - ALLOW_USER_SRP_AUTH
        - ALLOW_REFRESH_TOKEN_AUTH
      PreventUserExistenceErrors: ENABLED
      SupportedIdentityProviders:
        - COGNITO

  # --- DynamoDB ---
  BrainDumpTable:
    Type: AWS::DynamoDB::Table
    Properties:
      TableName: !Sub braindump-${Stage}
      BillingMode: PAY_PER_REQUEST
      AttributeDefinitions:
        - AttributeName: PK
          AttributeType: S
        - AttributeName: SK
          AttributeType: S
        - AttributeName: GSI1PK
          AttributeType: S
        - AttributeName: GSI1SK
          AttributeType: S
        - AttributeName: GSI2PK
          AttributeType: S
        - AttributeName: GSI2SK
          AttributeType: S
      KeySchema:
        - AttributeName: PK
          KeyType: HASH
        - AttributeName: SK
          KeyType: RANGE
      GlobalSecondaryIndexes:
        - IndexName: GSI1
          KeySchema:
            - AttributeName: GSI1PK
              KeyType: HASH
            - AttributeName: GSI1SK
              KeyType: RANGE
          Projection:
            ProjectionType: ALL
        - IndexName: GSI2
          KeySchema:
            - AttributeName: GSI2PK
              KeyType: HASH
            - AttributeName: GSI2SK
              KeyType: RANGE
          Projection:
            ProjectionType: ALL

  # --- API Gateway ---
  BrainDumpApi:
    Type: AWS::Serverless::Api
    Properties:
      Name: !Sub braindump-api-${Stage}
      StageName: !Ref Stage
      Cors:
        AllowMethods: "'GET,POST,PUT,DELETE,OPTIONS'"
        AllowHeaders: "'Content-Type,Authorization'"
        AllowOrigin: "'*'"
      Auth:
        DefaultAuthorizer: CognitoAuthorizer
        Authorizers:
          CognitoAuthorizer:
            UserPoolArn: !GetAtt UserPool.Arn

  # --- Lambda Functions ---
  CaptureFunction:
    Type: AWS::Serverless::Function
    Properties:
      FunctionName: !Sub braindump-capture-${Stage}
      CodeUri: capture/
      Handler: app.handler
      Layers:
        - !Ref SharedLayer
      Policies:
        - DynamoDBCrudPolicy:
            TableName: !Ref BrainDumpTable
        - SSMParameterReadPolicy:
            ParameterName: braindump/anthropic-api-key
      Events:
        PostCapture:
          Type: Api
          Properties:
            RestApiId: !Ref BrainDumpApi
            Path: /capture
            Method: POST

  ItemsFunction:
    Type: AWS::Serverless::Function
    Properties:
      FunctionName: !Sub braindump-items-${Stage}
      CodeUri: items/
      Handler: app.handler
      Layers:
        - !Ref SharedLayer
      Policies:
        - DynamoDBCrudPolicy:
            TableName: !Ref BrainDumpTable
      Events:
        GetItems:
          Type: Api
          Properties:
            RestApiId: !Ref BrainDumpApi
            Path: /items
            Method: GET
        GetItemsByType:
          Type: Api
          Properties:
            RestApiId: !Ref BrainDumpApi
            Path: /items/{type}
            Method: GET
        UpdateItem:
          Type: Api
          Properties:
            RestApiId: !Ref BrainDumpApi
            Path: /items/{itemId}
            Method: PUT
        DeleteItem:
          Type: Api
          Properties:
            RestApiId: !Ref BrainDumpApi
            Path: /items/{itemId}
            Method: DELETE
        GetDashboard:
          Type: Api
          Properties:
            RestApiId: !Ref BrainDumpApi
            Path: /dashboard
            Method: GET

  SharedLayer:
    Type: AWS::Serverless::LayerVersion
    Properties:
      LayerName: !Sub braindump-shared-${Stage}
      ContentUri: shared/
      CompatibleRuntimes:
        - python3.12
    Metadata:
      BuildMethod: python3.12

Outputs:
  ApiUrl:
    Value: !Sub "https://${BrainDumpApi}.execute-api.${AWS::Region}.amazonaws.com/${Stage}"
  UserPoolId:
    Value: !Ref UserPool
  UserPoolClientId:
    Value: !Ref UserPoolClient
  TableName:
    Value: !Ref BrainDumpTable
```

- [ ] **Step 6: Create samconfig.toml**

Create `backend/samconfig.toml`:
```toml
version = 0.1

[default.deploy.parameters]
stack_name = "braindump-dev"
resolve_s3 = true
capabilities = "CAPABILITY_IAM"
confirm_changeset = true
region = "us-east-1"
```

- [ ] **Step 7: Commit**

```bash
git add backend/
git commit -m "feat: add SAM template with Cognito, DynamoDB, API Gateway, Lambda scaffolding"
```

---

## Task 2: DynamoDB Helpers + Data Models

**Files:**
- Create: `backend/shared/__init__.py`
- Create: `backend/shared/models.py`
- Create: `backend/shared/dynamo.py`
- Create: `backend/tests/conftest.py`
- Create: `backend/tests/test_dynamo.py`

- [ ] **Step 1: Write test fixtures**

Create `backend/tests/conftest.py`:
```python
import os
import pytest
import boto3
from moto import mock_aws


@pytest.fixture
def aws_credentials():
    os.environ["AWS_ACCESS_KEY_ID"] = "testing"
    os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
    os.environ["AWS_SECURITY_TOKEN"] = "testing"
    os.environ["AWS_SESSION_TOKEN"] = "testing"
    os.environ["AWS_DEFAULT_REGION"] = "us-east-1"


@pytest.fixture
def dynamodb(aws_credentials):
    with mock_aws():
        client = boto3.resource("dynamodb", region_name="us-east-1")
        table = client.create_table(
            TableName="braindump-test",
            KeySchema=[
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "SK", "AttributeType": "S"},
                {"AttributeName": "GSI1PK", "AttributeType": "S"},
                {"AttributeName": "GSI1SK", "AttributeType": "S"},
                {"AttributeName": "GSI2PK", "AttributeType": "S"},
                {"AttributeName": "GSI2SK", "AttributeType": "S"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "GSI1",
                    "KeySchema": [
                        {"AttributeName": "GSI1PK", "KeyType": "HASH"},
                        {"AttributeName": "GSI1SK", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "GSI2",
                    "KeySchema": [
                        {"AttributeName": "GSI2PK", "KeyType": "HASH"},
                        {"AttributeName": "GSI2SK", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        table.wait_until_exists()
        os.environ["TABLE_NAME"] = "braindump-test"
        yield table
```

- [ ] **Step 2: Write data models**

Create `backend/shared/__init__.py`:
```python
```

Create `backend/shared/models.py`:
```python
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
```

- [ ] **Step 3: Write DynamoDB helper tests**

Create `backend/tests/test_dynamo.py`:
```python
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
```

- [ ] **Step 4: Run tests to verify they fail**

```bash
cd backend && python -m pytest tests/test_dynamo.py -v
```
Expected: FAIL — `shared.dynamo` module does not exist yet.

- [ ] **Step 5: Implement DynamoDB helpers**

Create `backend/shared/dynamo.py`:
```python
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
```

- [ ] **Step 6: Run tests to verify they pass**

```bash
cd backend && python -m pytest tests/test_dynamo.py -v
```
Expected: All PASS.

- [ ] **Step 7: Commit**

```bash
git add backend/shared/ backend/tests/conftest.py backend/tests/test_dynamo.py
git commit -m "feat: add DynamoDB helpers and data models with tests"
```

---

## Task 3: LLM Categorizer

**Files:**
- Create: `backend/capture/categorizer.py`
- Create: `backend/tests/test_categorizer.py`

- [ ] **Step 1: Write categorizer tests**

Create `backend/tests/test_categorizer.py`:
```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd backend && python -m pytest tests/test_categorizer.py -v
```
Expected: FAIL — module does not exist.

- [ ] **Step 3: Implement categorizer**

Create `backend/capture/categorizer.py`:
```python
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
        # Validate required fields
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
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd backend && python -m pytest tests/test_categorizer.py -v
```
Expected: All PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/capture/categorizer.py backend/tests/test_categorizer.py
git commit -m "feat: add LLM categorizer with Haiku integration and fallback"
```

---

## Task 4: Capture Lambda Handler

**Files:**
- Create: `backend/capture/app.py`
- Create: `backend/tests/test_capture.py`

- [ ] **Step 1: Write Capture Lambda tests**

Create `backend/tests/test_capture.py`:
```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd backend && python -m pytest tests/test_capture.py -v
```
Expected: FAIL — module does not exist.

- [ ] **Step 3: Implement Capture Lambda**

Create `backend/capture/app.py`:
```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd backend && python -m pytest tests/test_capture.py -v
```
Expected: All PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/capture/app.py backend/tests/test_capture.py
git commit -m "feat: add Capture Lambda handler with LLM categorization"
```

---

## Task 5: Items Lambda Handler

**Files:**
- Create: `backend/items/app.py`
- Create: `backend/tests/test_items.py`

- [ ] **Step 1: Write Items Lambda tests**

Create `backend/tests/test_items.py`:
```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd backend && python -m pytest tests/test_items.py -v
```
Expected: FAIL — module does not exist.

- [ ] **Step 3: Implement Items Lambda**

Create `backend/items/app.py`:
```python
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

    # Find the item's SK by scanning user items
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
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd backend && python -m pytest tests/test_items.py -v
```
Expected: All PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/items/app.py backend/tests/test_items.py
git commit -m "feat: add Items Lambda handler for dashboard, list, and update"
```

---

## Task 6: Frontend Scaffolding + Auth

**Files:**
- Create: `frontend/` (Vite + React + TypeScript + Tailwind)
- Create: `frontend/src/auth/AuthProvider.tsx`
- Create: `frontend/src/auth/LoginPage.tsx`
- Create: `frontend/src/auth/ProtectedRoute.tsx`
- Create: `frontend/src/api/client.ts`
- Create: `frontend/src/styles/index.css`

- [ ] **Step 1: Scaffold React project**

```bash
cd TaskTracker && npm create vite@latest frontend -- --template react-ts
cd frontend && npm install
npm install -D tailwindcss @tailwindcss/vite
npm install amazon-cognito-identity-js react-router-dom
```

- [ ] **Step 2: Configure Tailwind**

Update `frontend/vite.config.ts`:
```typescript
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
});
```

Create `frontend/src/styles/index.css`:
```css
@import "tailwindcss";

:root {
  --color-task: #f48fb1;
  --color-learning: #81c784;
  --color-idea: #ffb74d;
  --color-habit: #ce93d8;
  --color-project: #4fc3f7;
  --color-reminder: #ef5350;
}

body {
  @apply bg-gray-950 text-gray-100 min-h-screen;
}
```

Update `frontend/src/main.tsx` to import styles:
```typescript
import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./styles/index.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
```

- [ ] **Step 3: Create auth provider**

Create `frontend/src/auth/AuthProvider.tsx`:
```typescript
import {
  createContext,
  useContext,
  useState,
  useEffect,
  ReactNode,
} from "react";
import {
  CognitoUserPool,
  CognitoUser,
  AuthenticationDetails,
  CognitoUserAttribute,
  CognitoUserSession,
} from "amazon-cognito-identity-js";

const poolData = {
  UserPoolId: import.meta.env.VITE_COGNITO_USER_POOL_ID || "",
  ClientId: import.meta.env.VITE_COGNITO_CLIENT_ID || "",
};

const userPool = new CognitoUserPool(poolData);

interface AuthContextType {
  user: CognitoUser | null;
  loading: boolean;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (email: string, password: string) => Promise<void>;
  confirmSignUp: (email: string, code: string) => Promise<void>;
  signOut: () => void;
  getToken: () => Promise<string>;
}

const AuthContext = createContext<AuthContextType | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<CognitoUser | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const currentUser = userPool.getCurrentUser();
    if (currentUser) {
      currentUser.getSession((err: Error | null) => {
        if (!err) setUser(currentUser);
        setLoading(false);
      });
    } else {
      setLoading(false);
    }
  }, []);

  const signIn = (email: string, password: string): Promise<void> => {
    return new Promise((resolve, reject) => {
      const cognitoUser = new CognitoUser({
        Username: email,
        Pool: userPool,
      });
      const authDetails = new AuthenticationDetails({
        Username: email,
        Password: password,
      });
      cognitoUser.authenticateUser(authDetails, {
        onSuccess: () => {
          setUser(cognitoUser);
          resolve();
        },
        onFailure: reject,
      });
    });
  };

  const signUp = (email: string, password: string): Promise<void> => {
    return new Promise((resolve, reject) => {
      const attributes = [
        new CognitoUserAttribute({ Name: "email", Value: email }),
      ];
      userPool.signUp(email, password, attributes, [], (err) => {
        if (err) reject(err);
        else resolve();
      });
    });
  };

  const confirmSignUp = (email: string, code: string): Promise<void> => {
    return new Promise((resolve, reject) => {
      const cognitoUser = new CognitoUser({
        Username: email,
        Pool: userPool,
      });
      cognitoUser.confirmRegistration(code, true, (err) => {
        if (err) reject(err);
        else resolve();
      });
    });
  };

  const signOut = () => {
    user?.signOut();
    setUser(null);
  };

  const getToken = (): Promise<string> => {
    return new Promise((resolve, reject) => {
      if (!user) return reject(new Error("Not authenticated"));
      user.getSession((err: Error | null, session: CognitoUserSession | null) => {
        if (err || !session) return reject(err || new Error("No session"));
        resolve(session.getIdToken().getJwtToken());
      });
    });
  };

  return (
    <AuthContext.Provider
      value={{ user, loading, signIn, signUp, confirmSignUp, signOut, getToken }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be inside AuthProvider");
  return ctx;
}
```

- [ ] **Step 4: Create login page**

Create `frontend/src/auth/LoginPage.tsx`:
```typescript
import { useState } from "react";
import { useAuth } from "./AuthProvider";
import { useNavigate } from "react-router-dom";

export default function LoginPage() {
  const { signIn, signUp, confirmSignUp } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmCode, setConfirmCode] = useState("");
  const [mode, setMode] = useState<"signin" | "signup" | "confirm">("signin");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      if (mode === "signin") {
        await signIn(email, password);
        navigate("/");
      } else if (mode === "signup") {
        await signUp(email, password);
        setMode("confirm");
      } else {
        await confirmSignUp(email, confirmCode);
        await signIn(email, password);
        navigate("/");
      }
    } catch (err: any) {
      setError(err.message || "Something went wrong");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center px-4">
      <div className="w-full max-w-sm">
        <h1 className="text-3xl font-bold text-sky-400 text-center mb-8">
          BrainDump
        </h1>
        <form onSubmit={handleSubmit} className="space-y-4">
          <input
            type="email"
            placeholder="Email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full px-4 py-3 bg-gray-900 border border-gray-800 rounded-lg text-gray-100 placeholder-gray-500 focus:outline-none focus:border-sky-400"
            required
          />
          {mode !== "confirm" && (
            <input
              type="password"
              placeholder="Password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-4 py-3 bg-gray-900 border border-gray-800 rounded-lg text-gray-100 placeholder-gray-500 focus:outline-none focus:border-sky-400"
              required
            />
          )}
          {mode === "confirm" && (
            <input
              type="text"
              placeholder="Confirmation code"
              value={confirmCode}
              onChange={(e) => setConfirmCode(e.target.value)}
              className="w-full px-4 py-3 bg-gray-900 border border-gray-800 rounded-lg text-gray-100 placeholder-gray-500 focus:outline-none focus:border-sky-400"
              required
            />
          )}
          {error && (
            <p className="text-red-400 text-sm">{error}</p>
          )}
          <button
            type="submit"
            disabled={loading}
            className="w-full py-3 bg-sky-500 hover:bg-sky-400 text-white font-medium rounded-lg disabled:opacity-50"
          >
            {loading
              ? "..."
              : mode === "signin"
              ? "Sign In"
              : mode === "signup"
              ? "Sign Up"
              : "Confirm"}
          </button>
        </form>
        {mode === "signin" && (
          <p className="text-center text-gray-500 mt-4 text-sm">
            No account?{" "}
            <button
              onClick={() => setMode("signup")}
              className="text-sky-400 hover:underline"
            >
              Sign up
            </button>
          </p>
        )}
        {mode === "signup" && (
          <p className="text-center text-gray-500 mt-4 text-sm">
            Have an account?{" "}
            <button
              onClick={() => setMode("signin")}
              className="text-sky-400 hover:underline"
            >
              Sign in
            </button>
          </p>
        )}
      </div>
    </div>
  );
}
```

- [ ] **Step 5: Create protected route and API client**

Create `frontend/src/auth/ProtectedRoute.tsx`:
```typescript
import { Navigate } from "react-router-dom";
import { useAuth } from "./AuthProvider";

export default function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <p className="text-gray-500">Loading...</p>
      </div>
    );
  }

  return user ? <>{children}</> : <Navigate to="/login" />;
}
```

Create `frontend/src/api/client.ts`:
```typescript
const API_URL = import.meta.env.VITE_API_URL || "";

let getTokenFn: (() => Promise<string>) | null = null;

export function setTokenProvider(fn: () => Promise<string>) {
  getTokenFn = fn;
}

async function request(path: string, options: RequestInit = {}) {
  const token = getTokenFn ? await getTokenFn() : "";
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      Authorization: token,
      ...options.headers,
    },
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ error: "Request failed" }));
    throw new Error(error.error || `HTTP ${response.status}`);
  }

  return response.json();
}

export const api = {
  capture: (text: string) =>
    request("/capture", {
      method: "POST",
      body: JSON.stringify({ text }),
    }),

  getDashboard: () => request("/dashboard"),

  getItemsByType: (type: string, status?: string) => {
    const params = status ? `?status=${status}` : "";
    return request(`/items/${type}${params}`);
  },

  updateItem: (itemId: string, updates: { status: string }) =>
    request(`/items/${itemId}`, {
      method: "PUT",
      body: JSON.stringify(updates),
    }),
};
```

- [ ] **Step 6: Create App with routing**

Create `frontend/src/App.tsx`:
```typescript
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { useEffect } from "react";
import { AuthProvider, useAuth } from "./auth/AuthProvider";
import ProtectedRoute from "./auth/ProtectedRoute";
import LoginPage from "./auth/LoginPage";
import Dashboard from "./pages/Dashboard";
import CategoryView from "./pages/CategoryView";
import { setTokenProvider } from "./api/client";

function TokenSync() {
  const { getToken } = useAuth();
  useEffect(() => {
    setTokenProvider(getToken);
  }, [getToken]);
  return null;
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <TokenSync />
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route
            path="/"
            element={
              <ProtectedRoute>
                <Dashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/category/:type"
            element={
              <ProtectedRoute>
                <CategoryView />
              </ProtectedRoute>
            }
          />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}
```

- [ ] **Step 7: Commit**

```bash
git add frontend/
git commit -m "feat: scaffold React frontend with Cognito auth, routing, and API client"
```

---

## Task 7: Dashboard Page (Capture-First Home Screen)

**Files:**
- Create: `frontend/src/pages/Dashboard.tsx`
- Create: `frontend/src/components/CaptureInput.tsx`
- Create: `frontend/src/components/CategoryTiles.tsx`

- [ ] **Step 1: Create CaptureInput component**

Create `frontend/src/components/CaptureInput.tsx`:
```typescript
import { useState } from "react";
import { api } from "../api/client";

interface CaptureInputProps {
  onCapture?: () => void;
}

export default function CaptureInput({ onCapture }: CaptureInputProps) {
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(false);
  const [confirmation, setConfirmation] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!text.trim() || loading) return;

    setLoading(true);
    setConfirmation("");

    try {
      const result = await api.capture(text.trim());
      setConfirmation(result.message);
      setText("");
      onCapture?.();
      setTimeout(() => setConfirmation(""), 4000);
    } catch (err: any) {
      setConfirmation(`Error: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-gray-900 rounded-xl p-6 text-center">
      <p className="text-gray-400 mb-3">What's on your mind?</p>
      <form onSubmit={handleSubmit}>
        <input
          type="text"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Type anything..."
          className="w-full px-4 py-3 bg-gray-800 rounded-full text-gray-100 placeholder-gray-600 focus:outline-none focus:ring-2 focus:ring-sky-400"
          disabled={loading}
        />
        <div className="flex gap-2 mt-3 justify-center">
          <button
            type="submit"
            disabled={loading || !text.trim()}
            className="px-4 py-1.5 text-sm bg-sky-400/15 text-sky-400 rounded-full hover:bg-sky-400/25 disabled:opacity-50"
          >
            {loading ? "Thinking..." : "Dump it"}
          </button>
        </div>
      </form>
      {confirmation && (
        <p className="mt-3 text-sm text-green-400 animate-pulse">
          {confirmation}
        </p>
      )}
    </div>
  );
}
```

- [ ] **Step 2: Create CategoryTiles component**

Create `frontend/src/components/CategoryTiles.tsx`:
```typescript
import { useNavigate } from "react-router-dom";

interface CategoryTilesProps {
  counts: Record<string, number>;
}

const CATEGORIES = [
  { key: "task", label: "Tasks", color: "text-pink-400" },
  { key: "learning", label: "Learning", color: "text-green-400" },
  { key: "idea", label: "Ideas", color: "text-orange-400" },
  { key: "habit", label: "Habits", color: "text-purple-400" },
  { key: "project", label: "Projects", color: "text-sky-400" },
  { key: "reminder", label: "Reminders", color: "text-red-400" },
];

export default function CategoryTiles({ counts }: CategoryTilesProps) {
  const navigate = useNavigate();

  return (
    <div className="grid grid-cols-3 gap-2 sm:grid-cols-6">
      {CATEGORIES.map(({ key, label, color }) => (
        <button
          key={key}
          onClick={() => navigate(`/category/${key}`)}
          className="bg-gray-900 rounded-lg p-3 text-center hover:bg-gray-800 transition-colors"
        >
          <div className={`text-2xl font-bold ${color}`}>
            {counts[key] || 0}
          </div>
          <div className="text-xs text-gray-500 mt-1">{label}</div>
        </button>
      ))}
    </div>
  );
}
```

- [ ] **Step 3: Create Dashboard page**

Create `frontend/src/pages/Dashboard.tsx`:
```typescript
import { useState, useEffect } from "react";
import { useAuth } from "../auth/AuthProvider";
import { api } from "../api/client";
import CaptureInput from "../components/CaptureInput";
import CategoryTiles from "../components/CategoryTiles";

export default function Dashboard() {
  const { signOut } = useAuth();
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [loading, setLoading] = useState(true);

  const loadDashboard = async () => {
    try {
      const data = await api.getDashboard();
      setCounts(data.counts);
    } catch (err) {
      console.error("Failed to load dashboard:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  return (
    <div className="min-h-screen max-w-lg mx-auto px-4 py-6">
      <div className="flex justify-between items-center mb-6">
        <h1 className="text-xl font-bold text-sky-400">BrainDump</h1>
        <button
          onClick={signOut}
          className="text-sm text-gray-500 hover:text-gray-300"
        >
          Sign out
        </button>
      </div>

      <div className="space-y-4">
        <CaptureInput onCapture={loadDashboard} />

        {loading ? (
          <p className="text-center text-gray-500">Loading...</p>
        ) : (
          <CategoryTiles counts={counts} />
        )}
      </div>
    </div>
  );
}
```

- [ ] **Step 4: Verify frontend builds**

```bash
cd frontend && npm run build
```
Expected: Build succeeds with no errors.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/pages/Dashboard.tsx frontend/src/components/
git commit -m "feat: add Dashboard page with CaptureInput and CategoryTiles"
```

---

## Task 8: Category View Page

**Files:**
- Create: `frontend/src/pages/CategoryView.tsx`
- Create: `frontend/src/components/ItemCard.tsx`
- Create: `frontend/src/components/FilterChips.tsx`

- [ ] **Step 1: Create FilterChips component**

Create `frontend/src/components/FilterChips.tsx`:
```typescript
interface FilterChipsProps {
  active: string;
  onSelect: (filter: string) => void;
}

const FILTERS = ["all", "high", "overdue", "completed"];

const LABELS: Record<string, string> = {
  all: "All",
  high: "High Priority",
  overdue: "Overdue",
  completed: "Completed",
};

export default function FilterChips({ active, onSelect }: FilterChipsProps) {
  return (
    <div className="flex gap-2 flex-wrap">
      {FILTERS.map((filter) => (
        <button
          key={filter}
          onClick={() => onSelect(filter)}
          className={`px-3 py-1 text-xs rounded-full transition-colors ${
            active === filter
              ? "bg-sky-400/20 text-sky-400"
              : "bg-gray-800 text-gray-500 hover:text-gray-300"
          }`}
        >
          {LABELS[filter]}
        </button>
      ))}
    </div>
  );
}
```

- [ ] **Step 2: Create ItemCard component**

Create `frontend/src/components/ItemCard.tsx`:
```typescript
import { api } from "../api/client";

interface Item {
  itemId: string;
  title: string;
  rawText: string;
  type: string;
  status: string;
  priority: string;
  tags: string[];
  createdAt: string;
  dueDate?: string;
}

interface ItemCardProps {
  item: Item;
  onUpdate: () => void;
}

const PRIORITY_BORDERS: Record<string, string> = {
  high: "border-l-red-400",
  medium: "border-l-orange-400",
  low: "border-l-green-400",
};

const TYPE_COLORS: Record<string, string> = {
  task: "text-pink-400 bg-pink-400/10",
  learning: "text-green-400 bg-green-400/10",
  idea: "text-orange-400 bg-orange-400/10",
  habit: "text-purple-400 bg-purple-400/10",
  project: "text-sky-400 bg-sky-400/10",
  reminder: "text-red-400 bg-red-400/10",
};

function timeAgo(dateStr: string): string {
  const diff = Date.now() - new Date(dateStr).getTime();
  const hours = Math.floor(diff / 3600000);
  if (hours < 1) return "just now";
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  return `${days}d ago`;
}

export default function ItemCard({ item, onUpdate }: ItemCardProps) {
  const handleMarkDone = async () => {
    try {
      await api.updateItem(item.itemId, { status: "completed" });
      onUpdate();
    } catch (err) {
      console.error("Failed to update:", err);
    }
  };

  return (
    <div
      className={`bg-gray-900 rounded-lg p-3 border-l-4 ${
        PRIORITY_BORDERS[item.priority] || "border-l-gray-600"
      }`}
    >
      <div className="flex justify-between items-start">
        <div className="flex-1">
          <div className="flex items-center gap-2 mb-1">
            <span
              className={`text-xs px-2 py-0.5 rounded ${
                TYPE_COLORS[item.type] || "text-gray-400 bg-gray-800"
              }`}
            >
              {item.type}
            </span>
            {item.status === "completed" && (
              <span className="text-xs text-green-400">done</span>
            )}
          </div>
          <p className="text-sm text-gray-200">{item.title}</p>
          <p className="text-xs text-gray-500 mt-1">{timeAgo(item.createdAt)}</p>
        </div>
      </div>
      {item.status !== "completed" && (
        <div className="flex gap-2 mt-2">
          <button
            onClick={handleMarkDone}
            className="text-xs px-2 py-1 rounded bg-green-400/10 text-green-400 hover:bg-green-400/20"
          >
            Mark done
          </button>
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 3: Create CategoryView page**

Create `frontend/src/pages/CategoryView.tsx`:
```typescript
import { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import ItemCard from "../components/ItemCard";
import FilterChips from "../components/FilterChips";

const TYPE_LABELS: Record<string, string> = {
  task: "Tasks",
  learning: "Learning",
  idea: "Ideas",
  habit: "Habits",
  project: "Projects",
  reminder: "Reminders",
};

const TYPE_COLORS: Record<string, string> = {
  task: "text-pink-400",
  learning: "text-green-400",
  idea: "text-orange-400",
  habit: "text-purple-400",
  project: "text-sky-400",
  reminder: "text-red-400",
};

export default function CategoryView() {
  const { type } = useParams<{ type: string }>();
  const navigate = useNavigate();
  const [items, setItems] = useState<any[]>([]);
  const [filter, setFilter] = useState("all");
  const [loading, setLoading] = useState(true);

  const loadItems = async () => {
    if (!type) return;
    try {
      const status = filter === "completed" ? "completed" : filter === "all" ? undefined : "open";
      const data = await api.getItemsByType(type, status);
      let filtered = data.items;

      if (filter === "high") {
        filtered = filtered.filter((i: any) => i.priority === "high");
      }

      setItems(filtered);
    } catch (err) {
      console.error("Failed to load items:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setLoading(true);
    loadItems();
  }, [type, filter]);

  return (
    <div className="min-h-screen max-w-lg mx-auto px-4 py-6">
      <div className="flex items-center gap-3 mb-4">
        <button
          onClick={() => navigate("/")}
          className="text-sky-400 hover:text-sky-300"
        >
          &larr;
        </button>
        <h1 className={`text-lg font-bold ${TYPE_COLORS[type || ""] || "text-gray-100"}`}>
          {TYPE_LABELS[type || ""] || type}
        </h1>
        <span className="text-sm text-gray-500 ml-auto">
          {items.length} item{items.length !== 1 ? "s" : ""}
        </span>
      </div>

      <div className="mb-4">
        <FilterChips active={filter} onSelect={setFilter} />
      </div>

      {loading ? (
        <p className="text-center text-gray-500">Loading...</p>
      ) : items.length === 0 ? (
        <p className="text-center text-gray-500 mt-8">No items yet</p>
      ) : (
        <div className="space-y-2">
          {items.map((item: any) => (
            <ItemCard key={item.itemId} item={item} onUpdate={loadItems} />
          ))}
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 4: Verify frontend builds**

```bash
cd frontend && npm run build
```
Expected: Build succeeds.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/pages/CategoryView.tsx frontend/src/components/ItemCard.tsx frontend/src/components/FilterChips.tsx
git commit -m "feat: add CategoryView page with ItemCard and FilterChips"
```

---

## Task 9: End-to-End Verification

**Files:** None (testing only)

- [ ] **Step 1: Run all backend tests**

```bash
cd backend && python -m pytest tests/ -v
```
Expected: All tests PASS.

- [ ] **Step 2: Verify frontend builds clean**

```bash
cd frontend && npm run build
```
Expected: Build succeeds with no errors.

- [ ] **Step 3: Verify SAM template is valid**

```bash
cd backend && sam validate
```
Expected: Template is valid.

- [ ] **Step 4: Create .env.example for frontend**

Create `frontend/.env.example`:
```
VITE_API_URL=https://your-api-id.execute-api.us-east-1.amazonaws.com/dev
VITE_COGNITO_USER_POOL_ID=us-east-1_XXXXXXXXX
VITE_COGNITO_CLIENT_ID=your-client-id
```

- [ ] **Step 5: Final commit**

```bash
git add .
git commit -m "feat: complete Plan 1 - core infrastructure and quick capture MVP"
```
