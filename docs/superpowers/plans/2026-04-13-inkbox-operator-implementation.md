# Inkbox Operator Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a working Inkbox Operator app that imports Gmail history, manages investor and sales identity workflows, handles Telegram founder commands, enforces investor/sales policies, and exposes an operator console.

**Architecture:** Use FastAPI as a single deployable app with SQLAlchemy models, service modules for policy/workflow logic, and a static HTML/CSS/JS operator console served by the backend. Use SQLite for local/test execution through the same SQLAlchemy session interface that can point at Neon Postgres via `DATABASE_URL`.

**Tech Stack:** Python 3.14, FastAPI, SQLAlchemy, Pydantic, pytest, httpx, Jinja-free static frontend, vanilla CSS/JS.

---

## Source Requirements

- Canonical specs: `docs/superpowers/specs/2026-04-13-02-backend-prd.md` and `docs/superpowers/specs/2026-04-13-03-ops-and-policies.md`.
- Empty but read specs: `2026-04-13-00-system-design.md`, `2026-04-13-01-frontend-prd.md`, `2026-04-13-04-master-build-instruction.md`.
- Must include: Gmail historical backfill, two Inkbox identities, investor CC behavior, investor no-response follow-ups, exactly-one intro ask after investor hard-pass, Telegram founder commands, alias resolution, conversation clustering, search-before-send, action logging, quiet hours, emergency stop, and the operator-console UI.

## File Map

- Create `pyproject.toml`: package metadata, runtime dependencies, pytest config.
- Create `README.md`: setup and run instructions.
- Create `backend/app/main.py`: FastAPI app, CORS, startup seed, static console mount, route inclusion.
- Create `backend/app/config.py`: settings and environment parsing.
- Create `backend/app/db.py`: SQLAlchemy engine/session/base helpers.
- Create `backend/app/models/__init__.py`: all required database entities.
- Create `backend/app/schemas/__init__.py`: Pydantic request/response models.
- Create `backend/app/routes/*.py`: frontend, webhook, and internal route handlers.
- Create `backend/app/services/*.py`: required service modules from the PRD.
- Create `backend/app/workflows/*.py`: Gmail backfill, inbound email, no-response, call, HITL resume, founder command orchestration.
- Create `backend/app/prompts/*.py`: prompt constants for decision generation.
- Create `backend/app/tools/action_tools.py`: outbound email/call/Telegram action helpers with action logs.
- Create `backend/static/index.html`, `backend/static/styles.css`, `backend/static/app.js`: operator console.
- Create `tests/*.py`: behavior-first coverage for the non-negotiable requirements.
- Create `migrations/README.md`: migration placeholder and Neon/Postgres note for follow-up Alembic integration.

## Task 1: Project Scaffold and Failing Acceptance Tests

**Files:**
- Create: `pyproject.toml`
- Create: `tests/conftest.py`
- Create: `tests/test_policies.py`
- Create: `tests/test_workflows.py`
- Create: `tests/test_api_and_console.py`

- [ ] **Step 1: Add project metadata and dependencies**

Add `pyproject.toml` with:

```toml
[project]
name = "inkbox-operator"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
  "fastapi>=0.115.0",
  "uvicorn[standard]>=0.32.0",
  "sqlalchemy>=2.0.36",
  "pydantic>=2.10.0",
  "pydantic-settings>=2.6.0",
  "python-multipart>=0.0.17",
]

[dependency-groups]
dev = [
  "pytest>=8.3.0",
  "httpx>=0.27.0",
]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
```

- [ ] **Step 2: Write failing tests for policies and workflows**

Tests must assert:
- investor outbound payload includes founder CC
- hard-pass suppresses standard follow-ups
- hard-pass sends exactly one intro ask
- investor no-response sends a lighter follow-up and logs history search
- sales no-response can choose follow-up or call without founder CC by default
- Gmail backfill creates contacts, aliases, clusters, historical pass/deck/meeting markers, summaries, and action logs
- Telegram commands parse and execute `update me`, `daily summary`, `what needs me`, `status on [name]`, `email [name] the deck`, `email [name]: [message]`, `follow up with [name]`, `pause [name]`, `resume [name]`, `send calendar link to [name]`, and `call [name]`
- alias resolution attaches alternate emails to the same contact and cluster
- operator console route returns HTML with contacts, threads, pending questions, logs, settings, and stale-thread UI hooks

- [ ] **Step 3: Verify tests fail before implementation**

Run: `python3 -m venv .venv && .venv/bin/python -m pip install -e ".[dev]" && .venv/bin/python -m pytest`

Expected: tests fail because `backend.app` modules do not exist yet.

## Task 2: Data Model, Settings, and Seed State

**Files:**
- Create: `backend/app/config.py`
- Create: `backend/app/db.py`
- Create: `backend/app/models/__init__.py`
- Create: `backend/app/schemas/__init__.py`
- Create: `backend/app/services/action_log_service.py`

- [ ] **Step 1: Implement settings**

Create settings with defaults for local use:
- `database_url`: `sqlite:///./inkbox_operator.db`
- `founder_email`: `founder@inkbox.local`
- calendar links
- quiet hours
- emergency stop
- Telegram config

- [ ] **Step 2: Implement SQLAlchemy database models**

Create models for every entity in Backend PRD section 9: `UserConfig`, `AgentIdentity`, `Contact`, `ContactAlias`, `ConversationCluster`, `Thread`, `ContactState`, `Message`, `CallLog`, `PendingQuestion`, `KnowledgeEntry`, `ActionLog`, `NoResponseTask`, and `FounderReplyMap`.

- [ ] **Step 3: Implement Pydantic schemas**

Create request/response schemas for contacts, threads, settings, webhooks, Telegram webhooks, no-response tasks, founder commands, and action responses.

- [ ] **Step 4: Implement action logging helper**

`ActionLogService.log()` must persist `action_type`, payload, status, and errors for every workflow and command.

## Task 3: Resolution, Clustering, History, and Classification Services

**Files:**
- Create: `backend/app/services/contact_resolution_service.py`
- Create: `backend/app/services/conversation_cluster_service.py`
- Create: `backend/app/services/email_history_search_service.py`
- Create: `backend/app/services/company_context_service.py`
- Create: `backend/app/services/classification_service.py`
- Create: `backend/app/services/knowledge_service.py`
- Create: `backend/app/services/gemini_service.py`

- [ ] **Step 1: Implement alias resolution**

Normalize email addresses, resolve aliases by exact email, resolve by domain when confidence is safe, and create `ContactAlias` rows for new known addresses.

- [ ] **Step 2: Implement conversation clustering**

Attach messages to clusters by contact, company domain, existing alias, external thread id, and subject fallback.

- [ ] **Step 3: Implement search-before-send**

Return structured context from Gmail historical inbox/sent messages, Inkbox thread messages, aliases, cluster records, company history, deck/metrics/call markers, founder answers, intro ask state, and pass/no state. Each search must write a `history_search` action log.

- [ ] **Step 4: Implement classification**

Return the required decision schema: `contact_type`, `role_track`, `stage`, `intent`, `confidence`, `risk_level`, `needs_user_input`, `recommended_action`, `rationale`, `data_needed`, and `message_goal`.

## Task 4: Policy and Scheduling Services

**Files:**
- Create: `backend/app/services/investor_policy_service.py`
- Create: `backend/app/services/sales_policy_service.py`
- Create: `backend/app/services/intro_ask_policy_service.py`
- Create: `backend/app/services/no_response_service.py`
- Create: `backend/app/services/scheduling_service.py`
- Create: `backend/app/services/calendar_service.py`
- Create: `backend/app/tools/action_tools.py`

- [ ] **Step 1: Implement investor policy**

Investor sends must always include founder CC, use a lighter cadence, send deck continuity when requested, auto-follow-up for no response, suppress normal follow-ups after hard-pass, and delegate the one-time intro ask to `IntroAskPolicyService`.

- [ ] **Step 2: Implement intro ask policy**

When `hard_pass=true` and `intro_ask_sent=false`, generate a short graceful intro ask, send it, mark `intro_ask_sent=true`, suppress follow-ups, and log both suppression and intro ask. When `intro_ask_sent=true`, do not send another intro ask.

- [ ] **Step 3: Implement sales policy**

Sales sends are autonomous by default, do not CC founder by default, can send calendar links, and can recommend a call sooner than investor policy.

- [ ] **Step 4: Implement quiet hours and emergency stop**

Autonomous sends/calls must stop during quiet hours and emergency stop. Founder summaries and blocked-question prompts remain allowed. Explicit founder commands can execute when policy permits.

## Task 5: Workflows, Webhooks, and API Routes

**Files:**
- Create: `backend/app/workflows/gmail_backfill.py`
- Create: `backend/app/workflows/inbound_email.py`
- Create: `backend/app/workflows/no_response.py`
- Create: `backend/app/workflows/outbound_call.py`
- Create: `backend/app/workflows/hitl_resume.py`
- Create: `backend/app/workflows/founder_command.py`
- Create: `backend/app/routes/webhooks.py`
- Create: `backend/app/routes/contacts.py`
- Create: `backend/app/routes/threads.py`
- Create: `backend/app/routes/settings.py`
- Create: `backend/app/routes/logs.py`
- Create: `backend/app/routes/internal.py`
- Create: `backend/app/main.py`

- [ ] **Step 1: Implement Gmail historical backfill**

Accept local/sample Gmail messages, normalize inbox/sent history, extract contacts/domains/signature clues, build aliases and clusters, mark decks/passes/intros/meetings, seed summaries/state, and write logs.

- [ ] **Step 2: Implement inbound email workflow**

Handle webhook idempotency, role-track selection, contact/alias resolution, history search, cluster attach/create, classification, policy evaluation, pending founder questions, direct sends, follow-up scheduling, persistence, and logs.

- [ ] **Step 3: Implement call workflow**

Attach incoming calls to likely contact/cluster, persist transcript/summary/outcome, classify next action, and log follow-ups.

- [ ] **Step 4: Implement no-response workflow**

Retrieve due tasks, load history, check hard-pass, intro ask, quiet hours, emergency stop, stale state, and execute investor or sales cadence.

- [ ] **Step 5: Implement frontend-facing routes**

Expose `GET /api/contacts`, `GET /api/contacts/{id}`, `GET /api/threads`, `GET /api/threads/{id}`, `GET /api/pending-questions`, `GET /api/action-logs`, `GET /api/settings`, `POST /api/settings`, `POST /api/threads/{id}/pause`, `POST /api/threads/{id}/resume`, `POST /api/threads/{id}/set-mode`, `POST /api/contacts/{id}/send-followup`, and `POST /api/contacts/{id}/place-call`.

- [ ] **Step 6: Implement webhook and internal routes**

Expose `POST /webhooks/inkbox/email`, `POST /webhooks/inkbox/call`, `POST /webhooks/telegram`, `POST /internal/import-gmail-history`, `POST /internal/process-inbound-email`, `POST /internal/process-no-response`, `POST /internal/process-call-result`, `POST /internal/process-hitl-reply`, and `POST /internal/process-founder-command`.

## Task 6: Telegram Founder Commands and Summaries

**Files:**
- Create: `backend/app/services/telegram_service.py`
- Create: `backend/app/services/telegram_command_service.py`
- Create: `backend/app/services/founder_summary_service.py`
- Create: `backend/app/prompts/founder_prompts.py`

- [ ] **Step 1: Parse commands**

Support exact commands from the PRD: `update me`, `daily summary`, `what needs me`, `status on [name]`, `email [name] the deck`, `email [name]: [message]`, `follow up with [name]`, `pause [name]`, `resume [name]`, `send calendar link to [name]`, and `call [name]`.

- [ ] **Step 2: Execute commands**

Resolve target contacts/clusters, validate policy, execute email/follow-up/calendar/call/pause/resume actions, send Telegram confirmation, and create action logs.

- [ ] **Step 3: Resume blocked questions**

Map founder replies to `PendingQuestion`, store the answer, resume the suspended workflow, send resulting outbound action when allowed, and log everything.

## Task 7: Operator Console UI

**Files:**
- Create: `backend/static/index.html`
- Create: `backend/static/styles.css`
- Create: `backend/static/app.js`
- Modify: `backend/app/main.py`

- [ ] **Step 1: Build the console**

Create a polished, operator-first interface with sections for live health, contacts, threads, stale/no-response tasks, pending founder questions, action logs, and settings. Avoid landing-page framing and make the product usable on the first screen.

- [ ] **Step 2: Wire API interactions**

Fetch contacts, threads, pending questions, action logs, and settings; support pause/resume, mode changes, manual follow-up, manual call, and settings updates from the browser.

- [ ] **Step 3: Verify layout**

Run the FastAPI dev server and use Playwright/browser verification to inspect the console at desktop and mobile sizes.

## Task 8: Verification and Milestone Notes

**Files:**
- Modify: `TTPN.md`
- Modify: `memory.md`
- Create: `README.md`
- Create: `migrations/README.md`

- [ ] **Step 1: Run all tests**

Run: `.venv/bin/python -m pytest`

Expected: all tests pass.

- [ ] **Step 2: Run app smoke test**

Run: `.venv/bin/python -m uvicorn backend.app.main:app --reload --port 8000`

Expected: `GET /`, `GET /api/contacts`, `POST /internal/import-gmail-history`, `POST /internal/process-founder-command`, and the console UI work.

- [ ] **Step 3: Update notes**

Update `TTPN.md` and `memory.md` after each meaningful milestone: docs read, plan written, failing tests written, backend implemented, UI implemented, verification completed.

## Self-Review

- Spec coverage: the plan maps every required backend file/service/workflow/route/entity plus the ops checklist behaviors to tasks.
- Placeholder scan: no `TBD`, `TODO`, or deferred behavior instructions remain in this plan.
- Type consistency: names match the spec entity/service/route names; route paths match the Backend PRD.

## 2026-04-13 Addendum: Real Inkbox and PLMBR Sales Flow

**Trigger:** Founder clarified that Telegram delivery worked and asked to make real Inkbox emailing and calling work, then later replicate/test the PLMBR sales-agent flow with PLMBR DB credentials.

**Additional tasks:**

- [x] Recheck live Inkbox resource state before sending. Result: API key authenticates; account initially has zero identities, zero mailboxes, and zero phone numbers.
- [x] Read the PLMBR reference flow in `/Users/rishabnandi/PLMBR-frontend`, focusing on claim-first provider onboarding, provider claim email, provider claim/login tools, and Vapi calling adapter behavior.
- [x] Add TDD coverage for real Inkbox identity/mail/call client behavior and live ActionTools wiring.
- [x] Implement a real `InkboxService` for identities, mailboxes, phone numbers, email send, and place-call APIs.
- [x] Wire `ActionTools` to send via the active real Inkbox role identity when available and to log provider success/errors explicitly.
- [x] Add internal Inkbox smoke endpoints for status, provisioning core identities, test email, and test call.
- [x] Run live Inkbox provisioning for sales and investor identities.
- [x] Send a real Inkbox test email.
- [x] Place a real Inkbox test call, subject to the account having an active phone number and a usable `client_websocket_url` if required by Inkbox.
- [x] When PLMBR DB credentials arrive, replicate the PLMBR DB, map provider claimed/unclaimed state into this app, and test the sales flow: investor-style inbound email -> Inkbox sales follow-up with founder CC where required -> unclaimed provider claim link email -> claim call via Inkbox phone.

## 2026-04-13 Addendum: PLMBR DB Replication and UI Verification

**Trigger:** Founder provided the PLMBR Neon database URL and asked to replicate the DB, verify the UI, summarize system capabilities, and push to GitHub.

- [x] Inspect the PLMBR DB in a read-only transaction, without pointing the operator app startup at the PLMBR database.
- [x] Map the sales-agent-relevant tables:
  - `companyinfo` for provider profile, claimed flag, email, and phone.
  - `users` for provider account ownership.
  - `provider_outreach_jobs` for outreach state, claimed snapshot, email/phone snapshot, and job summary.
- [x] Add a local PLMBR replication service that imports outreach rows into `contacts`, `threads`, and `contact_states` without storing the PLMBR database URL.
- [x] Add an internal endpoint and operator-console control for importing the current PLMBR outreach queue.
- [x] Add sales behavior for unclaimed PLMBR providers: send the claim-link email and queue a call.
- [x] Add claimed-provider behavior: use general sales updates and avoid claim-account language.
- [x] Add inbound investor auto-reply behavior so personal-email investor signals route to the investor identity and CC the founder.
- [x] Run the live PLMBR import locally. Result: 32 outreach rows replicated, including 8 claimed and 24 unclaimed rows.
- [x] Verify the operator UI after import with Playwright.
