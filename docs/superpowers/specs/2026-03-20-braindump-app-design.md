# BrainDump App — Design Spec

## Overview

BrainDump is an LLM-powered personal assistant application for capturing, organizing, and acting on daily thoughts. Users quickly dump ideas, tasks, learnings, and reminders into a single text input. The LLM automatically categorizes, prioritizes, and takes action — creating calendar events, searching for resources, sending reminders, and proactively following up on stale items.

The app is cloud-hosted on AWS for multi-device access and supports multiple users.

## Core Concepts

### Two Interaction Modes

1. **Quick Capture** — minimal friction text input. Type a thought, hit enter, move on. The LLM categorizes and acts in the background.
2. **Review/Chat** — sit down with your assistant, review accumulated items, prioritize, and get help making progress on what matters.

### Item Categories

The LLM automatically categorizes braindumps into:

- **Task** — clear action to complete (e.g., "get car inspection done")
- **Learning** — something to understand better (e.g., "learn about LLM attention mechanisms")
- **Idea** — something to explore or build (e.g., "network tracking app for my house")
- **Habit** — recurring self-improvement goal (e.g., "practice coding weekly")
- **Project** — tied to specific ongoing work (e.g., "S3 impacts my RBI project")
- **Reminder** — time-sensitive thing to remember (e.g., "meeting with Fred on Saturday")

Items can relate to multiple categories. The LLM links related items automatically (e.g., an S3 learning item linked to an RBI project item).

### Item Lifecycle

- Items are **never auto-completed** — the user or the LLM (via chat) marks them done
- One-off tasks move to "completed" and get archived
- Ongoing items (habits, learning goals) are never truly "done" — the nudger checks in periodically
- The LLM proactively follows up: "You mentioned texting your friend back 4 days ago — did you do that?"

### Action Rules

- **Create freely** — the LLM auto-creates calendar events, OneNote pages, reminders without asking
- **Confirm before destructive actions** — the LLM asks before modifying or deleting existing calendar events, notes, or other external resources

## Architecture

### Stack

- **Frontend:** React (static SPA) hosted on S3 + CloudFront
- **Backend:** Python Lambda functions behind API Gateway
- **Database:** DynamoDB (single-table design)
- **Auth:** Amazon Cognito
- **LLM:** Claude Haiku (categorization, nudges), upgradeable to Sonnet for complex chat sessions
- **Scheduling:** EventBridge for follow-up nudger and digest builder
- **Notifications:** SNS (push, SMS), SES (email)

### System Components

```
Frontend (React on S3/CloudFront)
    │
    ▼
API Gateway + Cognito Authorizer
    │
    ├── Capture Lambda (categorize, enrich, trigger actions)
    ├── Chat Lambda (review/converse, orchestrate integrations)
    └── Integration Lambdas (one per external service)
    │
    ▼
DynamoDB (braindumps, conversations, user preferences)

EventBridge (scheduled)
    ├── Follow-up Nudger Lambda
    └── Daily/Weekly Digest Builder Lambda
```

### Capture Lambda Flow

1. Receive raw text from user
2. Query recent braindump titles/IDs for context
3. Send structured prompt to Haiku — returns JSON with: type, title, priority, tags, dueDate, relatedItems, suggestedActions
4. Store enriched braindump in DynamoDB
5. If suggestedActions includes integration triggers (add_calendar_event, web_search, create_reminder), invoke relevant Integration Lambda
6. Return confirmation to UI: "Got it — added 'Meeting with Fred' as a reminder for Saturday and created a Google Calendar event."

### Chat Lambda Flow

1. Load user's braindump items and conversation history
2. On session start, proactively summarize what needs attention
3. Converse naturally — user can ask to prioritize, take actions, mark items done, or explore topics
4. Orchestrate Integration Lambdas as needed during conversation
5. Persist conversation history for continuity

### Follow-up Nudger Flow

1. EventBridge triggers daily (configurable per user)
2. Query all open items for the user
3. Send to Haiku: "Which items should the user be nudged about? Consider overdue dates, staleness, stated importance."
4. Haiku returns prioritized nudge list
5. Send notifications via user's preferred channel (push, email, SMS)
6. Update lastNudgedAt to prevent repeat nudges

## Data Model

### DynamoDB Single-Table Design

**Braindump Item**
```
PK: USER#<userId>
SK: ITEM#<timestamp>#<itemId>
type: "task" | "learning" | "idea" | "habit" | "project" | "reminder"
rawText: string (original user input)
title: string (LLM-generated concise title)
status: "open" | "in_progress" | "completed" | "archived"
priority: "high" | "medium" | "low"
tags: string[] (LLM-generated)
relatedItems: string[] (IDs of related braindumps)
dueDate: string | null (ISO date, LLM-extracted)
lastNudgedAt: string | null (ISO datetime)
createdAt: string (ISO datetime)
updatedAt: string (ISO datetime)
```

**Conversation History**
```
PK: USER#<userId>
SK: CONV#<sessionId>#<messageIndex>
role: "user" | "assistant"
content: string
referencedItems: string[] (braindump IDs discussed)
createdAt: string (ISO datetime)
```

**User Preferences**
```
PK: USER#<userId>
SK: PROFILE
email: string
notificationPreferences: { email: boolean, sms: boolean, push: boolean }
nudgeFrequency: "daily" | "weekly" | "custom"
integrations: { outlook: { connected: boolean, ... }, googleCal: { ... }, oneNote: { ... } }
timezone: string
```

**Global Secondary Indexes**
- **GSI1** — PK: `USER#<userId>`, SK: `TYPE#<type>#<status>#<timestamp>` — query by category and status, with timestamp suffix for deterministic sort order
- **GSI2** — PK: `USER#<userId>`, SK: `DUE#<dueDate>` — query by due date for nudger

## Integrations

### Outlook (Microsoft Graph API)
- Read/create calendar events
- Read/send emails for nudge notifications
- OAuth 2.0 authentication flow
- Auto-create events when braindump mentions meetings or deadlines
- Confirm before modifying or deleting existing events

### Google Calendar (Google Calendar API)
- Read/create events
- OAuth 2.0 authentication flow
- LLM detects Google Meet vs Outlook context and routes to correct calendar
- V1: user sets a primary calendar in preferences. If both are connected, LLM uses context clues (e.g., "Google Meetings" in input) to override, but defaults to primary

### OneNote (Microsoft Graph API)
- Create pages in designated notebook/section
- Save learning resources, notes, and summaries
- Auto-create scratch pages for learning goals
- Confirm before modifying existing pages

### Web Search (Tavily API or similar)
- Triggered for learning goals and ideas
- LLM formulates search query from raw braindump text
- Returns top 3-5 resources with summaries
- Stores results as metadata on the braindump item

### Notifications
- **Push:** AWS SNS + service worker on frontend
- **Email:** AWS SES (free tier)
- **SMS:** AWS SNS (for high-priority nudges, if enabled)
- User configures preferred channels and quiet hours in preferences

### Integration Architecture
- Each integration is its own Lambda function behind an internal API
- Capture Lambda and Chat Lambda orchestrate — they never call external APIs directly
- Adding a new integration = adding one Lambda + its auth config
- Each integration can be tested and rate-limited independently
- Failed integrations don't block capture — the braindump is saved and the action is queued for retry

## UI Design

### Home Screen: Capture-First Dashboard
- Input box centered and prominent: "What's on your mind?"
- Two action modes below input: "Dump it" (quick capture) and "Chat about it" (opens review mode)
- Category count tiles: Tasks (pink), Learning (green), Ideas (orange), Habits (purple) — tap to drill into category view
- Active nudge displayed at bottom of home screen
- User avatar / settings in top right corner
- Dark theme throughout

### Chat/Review Mode: Split View
- **Left panel:** scrollable list of braindump items, sorted by priority/age, color-coded by category
- **Right panel:** contextual chat with assistant about the selected item
- Click an item on the left to discuss it on the right
- Assistant proactively summarizes what needs attention when entering chat mode
- **Mobile:** list view that opens full-screen chat when tapping an item

### Category View: Card List with Quick Actions
- Accessed by tapping a category tile on the dashboard
- Each item is a card with color-coded priority border (red = overdue, orange = medium, green = scheduled)
- Inline quick actions: "Mark done", "Chat about it"
- Filter chips at top: All, High Priority, Overdue, Completed
- Back arrow to return to dashboard

### Responsive Behavior
- **Desktop:** full layout with split view in chat mode
- **Mobile:** stacked layout, bottom navigation bar, chat opens as full-screen overlay
- Quick capture input is always accessible — it's the first thing you see on any device

## Authentication

- Amazon Cognito managed auth
- Simple email/password sign-up
- Minimal friction — whatever is easiest to implement securely
- Multi-user support from day one (each user's data is isolated by userId partition key)

## LLM Strategy

- **Claude Haiku** for all operations by default — fast, cheap, capable enough for categorization and light agentic tasks
- **V1 consideration:** Chat mode may benefit from Sonnet for complex planning conversations. Start with Haiku everywhere, evaluate during testing, and upgrade chat to Sonnet if quality is insufficient
- Structured JSON output for categorization; conversational output for chat mode
- System prompts tailored per Lambda function (categorizer vs chat vs nudger)

## Cost Considerations

- **Serverless:** near-zero cost at low usage, scales with demand
- **DynamoDB:** on-demand pricing, pennies for personal use
- **Haiku API:** ~$0.25/M input tokens, $1.25/M output tokens — very affordable for personal use
- **S3 + CloudFront:** minimal for static hosting
- **Cognito:** free tier covers 50,000 MAU
- **SES/SNS:** free tier covers notification volume for personal use
