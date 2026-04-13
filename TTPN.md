# TTPN

## 2026-04-13 Milestones

- Read `AGENTS.md`, `TTPN.md`, `memory.md`, and all files in `docs/superpowers/specs/`.
- Confirmed this workspace is not a git repository.
- Confirmed `AGENTS.md`, `TTPN.md`, `memory.md`, `2026-04-13-00-system-design.md`, `2026-04-13-01-frontend-prd.md`, and `2026-04-13-04-master-build-instruction.md` were empty before implementation notes.
- Source requirements are in `2026-04-13-02-backend-prd.md` and `2026-04-13-03-ops-and-policies.md`.

## Current Focus

- Create implementation plans in `docs/superpowers/plans/`.
- Build the full Inkbox Operator application with backend workflows, Telegram commands, policy behavior, Gmail historical backfill, alias/cluster/history handling, and operator-console UI.

## Plan Milestone

- Created implementation plan at `docs/superpowers/plans/2026-04-13-inkbox-operator-implementation.md`.
- Selected single FastAPI app architecture with SQLAlchemy data models, static operator console, and local SQLite/test support while preserving `DATABASE_URL` compatibility for Neon Postgres.

## Test Milestone

- Created acceptance tests for policies, Gmail backfill, alias clustering, Telegram commands, API routes, and console UI hooks.
- Created `.venv`, installed project dependencies, and ran `.venv/bin/python -m pytest`.
- Verified the red phase: tests fail because `backend.app.db` does not exist yet.

## Implementation Milestone

- Added FastAPI/SQLAlchemy backend scaffold with required database entities, routes, services, workflows, prompts, tools, and two seeded Inkbox identities.
- Added operator-console static UI with contacts, threads, stale threads, pending founder questions, action logs, and settings panels.

## Verification Milestone

- Ran `.venv/bin/python -m pytest`.
- Result: 9 passed, 2 FastAPI `on_event` deprecation warnings.
- Started FastAPI at `http://127.0.0.1:8000`, verified `/`, `/favicon.ico`, and `/api/settings`.
- Captured desktop and mobile screenshots via Playwright CLI.
- Ran `NODE_PATH=/Users/rishabnandi/.npm/_npx/dc432ddbb3e0bdd9/node_modules npx --yes -p @playwright/test@1.40.0 playwright test tests/playwright_smoke.spec.js --reporter=line`.
- Result: 1 Playwright smoke test passed.
- Live server moved to a detached `screen` session named `inkbox_operator`.
- Final fresh pass after README/notes: `.venv/bin/python -m pytest` stayed at 9 passed, the Playwright smoke test stayed at 1 passed, `/` returned 200 HTML, and `/health` returned `{"status":"ok","service":"inkbox-operator"}`.

## Live Provider Milestone

- Confirmed `.env` has real Gmail agent OAuth credentials, Telegram bot credentials, and Inkbox API key without printing secret values.
- Confirmed Gmail connector access by listing real Gmail label counts.
- Added real Gmail OAuth/API client support for recent-history import and self-addressed smoke send.
- Added real Telegram bot API send support.
- Ran live Gmail import through `/internal/import-real-gmail-history` with query `in:anywhere newer_than:30d` and `max_results=5`: fetched 5 real Gmail messages, imported 5, created 4 state records, and logged 5 import actions.
- Ran live Telegram send through `/internal/send-real-telegram-test`: Telegram returned `ok=true`, a private chat type, and message id 5.
- Ran live Gmail self-addressed send through `/internal/send-real-gmail-test`: Gmail returned message id and thread id, `to_self=true`, and the app logged action id 7.
- Verified the live Gmail smoke email is searchable in the actual mailbox with one matching result.
- Final provider-code verification: `.venv/bin/python -m pytest` passed 13 tests with 2 FastAPI deprecation warnings; Playwright smoke passed 1 test; `/health` returned OK and `/` returned 200 HTML.
- Moved `httpx` into runtime dependencies for the live Gmail client and reran `.venv/bin/python -m pip install -e ".[dev]"`, `.venv/bin/python -m pytest`, Playwright smoke, and `/health`; results stayed green.

## Inkbox Live Mail/Call Milestone

- Confirmed Telegram delivery with the founder, so Telegram debugging is no longer active.
- Rechecked real Inkbox account state: API key authenticates, but the org initially returned zero identities, zero mailboxes, and zero phone numbers.
- Read PLMBR frontend/backend provider-claim flow: unclaimed providers receive a claim email with a claim link and the call agent asks them to verify email/claim the account; claimed providers receive general login/update help. PLMBR uses Vapi and existing email providers there; this app must use Inkbox.
- Added TDD coverage for an Inkbox client and live ActionTools mail/call wiring. Red phase failed because `InkboxService` had no constructor/client methods and `ActionTools` could not accept live Inkbox wiring.
- Implemented `InkboxService` for identities, mailboxes, phone numbers, email send, and call placement against the official Inkbox API endpoints.
- Updated ActionTools to send through a real Inkbox mailbox/number when the role identity has one, while logging provider success/error state explicitly.
- Added internal Inkbox status/provision/email/call smoke endpoints.
- Verification after patch: `.venv/bin/python -m pytest -q` passed 16 tests with the existing 2 FastAPI deprecation warnings.
- Provisioned live Inkbox resources:
  - `inkbox-sales` with `inkbox-sales@inkboxmail.com` and a toll-free sales number.
  - `inkbox-investor` with `inkbox-investor@inkboxmail.com` and a toll-free investor number.
- Sent real Inkbox sales email smoke to the configured Gmail profile address. Inkbox returned `status=sent`, and Gmail API search found one matching received message.
- Added `/ws/inkbox/call-agent`, a text-mode Inkbox websocket call-agent smoke endpoint. Red test failed first because the endpoint was missing; green test passed after implementation.
- Created a temporary Cloudflare tunnel and placed a real Inkbox call to the founder-requested number through the sales number with the public websocket URL.
- Inkbox accepted the call, reported `status=ringing`, then detail fetch showed `status=completed`, `use_inkbox_tts=true`, `use_inkbox_stt=true`, and `hangup_reason=voicemail`.
- Local Uvicorn logs confirmed Inkbox opened and closed `WebSocket /ws/inkbox/call-agent`.
- Transcript fetch returned an empty list because the call hit voicemail and ended quickly.
- Final verification for this milestone: `.venv/bin/python -m pytest -q` passed 17 tests with 2 FastAPI deprecation warnings; `/health` returned OK; `/internal/inkbox/status` returned 2 identities, 2 mailboxes, and 2 phone numbers with linked sales/investor channels; Playwright operator-console smoke passed 1 test.
- On founder request, placed another live Inkbox sales call to the founder-requested number using a temporary Cloudflare tunnel. Inkbox returned call id `d47109eb-277c-4d20-b082-1c97c2b481f6`, `status=completed`, `hangup_reason=local`, STT/TTS enabled, and Uvicorn logs confirmed a websocket connection to `/ws/inkbox/call-agent`. The tunnel was shut down afterward.
- Investigated founder report that the call connected but no agent speech was audible. Live call `d0b01ad3-2b93-492e-8b64-5ffae68e5902` showed Inkbox STT/TTS enabled and remote transcripts captured, but no local transcript rows, while Uvicorn showed the app sent `text` fields instead of Inkbox's documented `delta` chunks.
- Added a failing regression test for the Inkbox websocket TTS event shape, then changed `/ws/inkbox/call-agent` to wait for caller speech, send documented `{"event":"text","delta":...,"done":false}` followed by `{"event":"text","done":true}`, and keep the response short to reduce barge-in collisions.
- Verification after the TTS payload fix: `tests/test_inkbox_call_agent.py` passed 4 tests with 2 FastAPI deprecation warnings.
- Restarted the detached `inkbox_operator` server and placed live call `355a3f79-0b25-4335-9dc4-e54649b4bccb` through the sales Inkbox number. Inkbox reported `status=completed`, `hangup_reason=remote`, `use_inkbox_tts=true`, and `use_inkbox_stt=true`; transcript fetch now includes local agent rows saying `I can hear you now. Inkbox text to speech is live.`
- Final verification after this audio fix: `.venv/bin/python -m pytest -q` passed 20 tests with 2 FastAPI deprecation warnings, and both local `/health` plus the temporary Cloudflare tunnel `/health` returned OK before tunnel shutdown.

## PLMBR DB Replication Milestone

- Received the PLMBR Neon database URL and treated it as a source secret. The URL was used in process environment only and not written to tracked files.
- First Neon connection attempt with a startup read-only parameter failed because the pooled Neon endpoint rejects that startup option. Reconnected normally and ran an explicit `BEGIN READ ONLY` transaction before catalog and data inspection.
- Read-only inspection found the sales-agent-relevant source tables: `companyinfo`, `users`, `provider_outreach_jobs`, `provider_contact_overrides`, and `provider_call_attempts`.
- Source counts included 129,289 `companyinfo` rows, 32 `provider_outreach_jobs` rows, 269 claimed production providers, and 129,020 unclaimed production providers.
- Added PLMBR provider replication into the local operator DB. It maps provider UUID, business name, claimed status, provider email/phone, outreach state, and job summary into sales contacts, threads, contact state, and audit logs.
- Added an operator-console PLMBR panel and `/internal/plmbr/replicate-provider-outreach` endpoint for importing the current PLMBR outreach queue.
- Added sales behavior for replicated providers:
  - unclaimed provider: send claim-link email and queue an Inkbox sales call.
  - claimed provider: send the general sales update flow without a claim ask.
- Added inbound investor auto-reply behavior so investor-signal emails from personal domains route to the investor track and CC the founder.
- Ran the live PLMBR replication endpoint locally with a limit of 32. Result: 32 outreach rows processed, 8 claimed and 24 unclaimed, with 32 PLMBR replication audit logs.
- Current local operator state after import: 37 contacts, 33 sales contacts, 37 threads, and 31 PLMBR-sourced threads.
- Added `.gitignore` so `.env`, `.venv`, local DB files, test output, and dependency/cache folders are not pushed.
- Final verification after PLMBR/UI changes: `.venv/bin/python -m pytest -q` passed 25 tests with 2 FastAPI deprecation warnings; Playwright operator-console smoke passed 1 test; `/health` returned OK; `/internal/inkbox/status` returned 2 identities, 2 mailboxes, and 2 phone numbers; tracked-file secret scan found no PLMBR DB URL or provider credential values.
- Initialized git on `main`, committed the application, and pushed to `https://github.com/RshieRish/plmbr-talk-good-boy.git`.

## Local Demo Verification Milestone

- Kept the local detached `screen` server `inkbox_operator` running at `http://127.0.0.1:8000`.
- Verified `/health`, `/api/contacts`, `/api/threads`, `/api/pending-questions`, `/api/action-logs`, `/api/settings`, and `/internal/inkbox/status` against the live local server.
- Verified Inkbox provider state still reports 2 identities, 2 mailboxes, and 2 phone numbers.
- Ran the PLMBR Provider Replica flow through the operator console UI. Browser click returned HTTP 200 from `/internal/plmbr/replicate-provider-outreach` with 32 imported rows, 8 claimed, and 24 unclaimed, then rendered `ok` in the PLMBR panel.
- Ran safe blocked live-action guards: test email without a real recipient returned blocked, and test call without a phone number returned blocked.
- Found and fixed mobile horizontal overflow in the operator console by wrapping long row/log strings and allowing panel headings/row titles to wrap.
- Final verification after the UI fix: `pytest -q` passed 25 tests with 2 FastAPI deprecation warnings; Playwright operator-console smoke passed 1 test; desktop and mobile browser checks rendered 7 panels with no console errors and no horizontal overflow; recent Uvicorn logs had no 4xx/5xx/error/traceback lines.

## Operator Button Feedback Milestone

- Investigated a report that frontend buttons were not working.
- Safe browser reproduction showed the backend actions were firing successfully for Refresh, Pause, Resume, Manual mode, Save settings, and PLMBR Provider Replica import, but the UI did not show visible in-flight/success/failure feedback.
- Added an operator status banner with `aria-live` feedback, disabled clicked buttons while requests are in flight, and surfaced API result statuses such as `paused`, `active`, `mode_updated`, and `ok`.
- Added Playwright coverage that fails without visible button feedback and passes when Refresh displays `Refresh done.`
- Verification: Playwright operator-console smoke passed 2 tests; a deeper safe-click browser script confirmed Refresh/Pause/Resume/Manual mode/PLMBR Import all returned 200 and displayed visible status feedback; `pytest -q` passed 25 tests with 2 FastAPI deprecation warnings.

## Soldwithsweeney Investor Reply Fix Milestone

- 2026-04-13 19:37 EDT: Investigated the soldwithsweeney investment email refresh path. The app had imported the inbound investment email and created a local outbound row, but Inkbox rejected the live send with a provider error.
- Added regression coverage for retrying Gmail backfill auto-processing when the previous outbound row only represents a failed Inkbox provider attempt.
- Added regression coverage for nested action-log serialization so `/internal/import-real-gmail-history` can return auto-processing results without FastAPI/Pydantic choking on ORM `ActionLog` objects.
- Added a live-send guard so placeholder `.local` CC addresses stay in local audit history but are not sent to the Inkbox API.
- Investor and intro-ask CC behavior now reads the operator settings email from the local `UserConfig` row when it is real, falling back to config defaults otherwise.
- Updated the local operator settings founder CC email to `rishierish@plmbr.app`, matching the PLMBR recipient on the soldwithsweeney investment email.
- Retried only the existing soldwithsweeney investment message. Gmail backfill skipped the duplicate import, auto-processed 1 message, and Inkbox accepted the real investor reply from `inkbox-investor@inkboxmail.com` to `soldwithsweeneyfordeployment@gmail.com` with CC `rishierish@plmbr.app`.
- Inkbox returned `status=sent`, message id `4c56dde0-8ee7-4025-9c21-d1ca96991e38`, and thread id `e435ffb4-a2b1-4009-a92c-0819243fa86c`; the local outbound row is message id 21 and action log id 251.
- A second duplicate-check run for that exact same message skipped the duplicate and auto-processed 0 messages; investor send-log count stayed unchanged at 2, so the successful retry does not trigger a second live email.
- Latest verification at this milestone: `.venv/bin/pytest -q` passed 32 tests with 2 FastAPI deprecation warnings; Playwright operator-console smoke passed 2 tests; `/health` returned OK from the restarted local server; `/api/action-logs` shows the soldwithsweeney investor send with `inkbox_live_sent=true`.

## Real PLMBR Demo Call Button Milestone

- 2026-04-13 19:49 EDT: Added a real PLMBR provider demo flow behind a UI button labeled `Demo Call`. Despite the label, the backend route is intentionally a live-action flow, not a smoke test.
- Added `PlmbrDemoCallService`, which upserts `rishabnandi@gmail.com` as an unclaimed PLMBR provider, places the Inkbox sales call first, and only sends the claim-link email if the Inkbox call provider reports `inkbox_live_placed=true`.
- The demo flow uses the sales Inkbox identity, sends to `rishabnandi@gmail.com`, defaults the provider phone to the previously confirmed `9788720080`, and creates a PLMBR-style claim link at `https://www.plmbr.app/provider/signup?claim=<provider_uuid>`.
- The flow sends a live Telegram confirmation after the call/email decision, so Telegram is verified as part of the same provider flow instead of through a standalone smoke endpoint.
- Added a PLMBR-specific Inkbox call-agent script at `/ws/inkbox/call-agent?script=plmbr_claim` so the call talks about claiming the PLMBR provider account.
- Added operator-console support for the `Demo Call` button and visible result feedback, with Playwright intercept coverage so automated tests can click it without placing a live call.
- Ran the real provider flow once with a temporary Cloudflare tunnel and client websocket URL. Inkbox accepted a real outbound sales call from `+18777430210` to `+19788720080` with call id `37189e7d-050e-43fa-866e-8fecae437248`.
- The claim email was sent only after the call was accepted. Inkbox accepted the email from `inkbox-sales@inkboxmail.com` to `rishabnandi@gmail.com`, subject `Claim your PLMBR provider account`, with message id `5a3e6955-dc30-4681-bdc9-4f4e251b3db8`.
- The claim link sent in the email was `https://www.plmbr.app/provider/signup?claim=a05ce655-9923-51c2-bdc6-35d77ba73ccc`.
- The same flow sent a live Telegram confirmation; Telegram returned `ok=true` with private message id 7.
- Inkbox call-detail verification returned `status=completed`, `hangup_reason=voicemail`, `use_inkbox_tts=true`, and `use_inkbox_stt=true`; transcript rows were empty because the call hit voicemail.
- Inkbox mail-detail verification returned HTTP 200 and `status=sent` for the claim email. Gmail API search on the connected Gmail account did not find that exact claim email, which likely means the connected mailbox is not the `rishabnandi@gmail.com` inbox or delivery/indexing had not landed there yet.
- Added tunnel-aware websocket inference for the `Demo Call` route when the app is opened over HTTPS, and started a detached `screen` tunnel at `https://palestinian-musician-postings-glass.trycloudflare.com` so the UI button can run the real call-agent script.
- Verification at this milestone: `.venv/bin/pytest -q` passed 35 tests with 2 FastAPI deprecation warnings; Playwright operator-console smoke passed 2 tests; local `/health` and tunnel `/health` returned OK.
