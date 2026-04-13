# Memory

## Project Facts

- Workspace: `/Users/rishabnandi/inkbox_hackathon`.
- The repository is now a git repo on local `main`, with `origin` pointing at `https://github.com/RshieRish/plmbr-talk-good-boy.git`.
- `AGENTS.md` exists but was empty at first read.
- Specs `2026-04-13-00-system-design.md`, `2026-04-13-01-frontend-prd.md`, and `2026-04-13-04-master-build-instruction.md` exist but were empty at first read.
- Canonical requirements are in `docs/superpowers/specs/2026-04-13-02-backend-prd.md` and `docs/superpowers/specs/2026-04-13-03-ops-and-policies.md`.

## Non-Negotiable Requirements

- Include Gmail historical backfill.
- Include two Inkbox identities: investor and sales.
- Investor outbound email must CC founder.
- Investor no-response follow-ups must run.
- Investor hard-pass flow must suppress standard follow-ups and send exactly one graceful intro ask.
- Include Telegram founder commands and blocked-question replies.
- Include contact alias resolution, conversation clustering, search-before-send history context, no-response scheduling, action logging, quiet hours, emergency stop, and operator-console UI.

## Implementation Direction

- Plan file: `docs/superpowers/plans/2026-04-13-inkbox-operator-implementation.md`.
- App shape: FastAPI backend with SQLAlchemy persistence and a static vanilla HTML/CSS/JS operator console served by FastAPI.
- Local/test database: SQLite via SQLAlchemy. Production-compatible configuration: `DATABASE_URL`, intended for Neon Postgres.

## Test Status

- `.venv` exists with FastAPI, SQLAlchemy, Pydantic, pytest, httpx, and Uvicorn installed from `pyproject.toml`.
- Acceptance tests currently fail at import time because the backend package has not been implemented yet. This is the intentional TDD red phase.

## Implemented Surface

- Backend now includes FastAPI app wiring, SQLAlchemy entities, route modules, workflow modules, policy services, Telegram command handling, and static operator-console files.
- The seeded identities are `inkbox-investor` and `inkbox-sales`.
- `.venv/bin/python -m pytest` passes: 9 tests passed with 2 FastAPI `on_event` deprecation warnings.
- Browser smoke passes with `@playwright/test@1.40.0`: the operator console loads, renders six panels, exposes Refresh, and records no page console/page errors in the smoke spec.
- FastAPI is running in detached `screen` session `inkbox_operator` at `http://127.0.0.1:8000`.
- Final verification after docs: pytest 9 passed with the same 2 FastAPI deprecation warnings; Playwright smoke 1 passed; `/` and `/health` responded successfully from the detached server.

## Live Provider Results

- `.env` contains real Gmail agent OAuth credentials and Telegram bot credentials; do not print their values.
- Real Gmail label listing succeeded via the Gmail connector before the app client was added.
- Real app Gmail import succeeded: `POST /internal/import-real-gmail-history` with `in:anywhere newer_than:30d`, `max_results=5` fetched and imported 5 actual Gmail messages.
- Real Telegram send succeeded: `POST /internal/send-real-telegram-test` returned `telegram_ok=true`, private chat, message id 5.
- Real Gmail send succeeded: `POST /internal/send-real-gmail-test` sent a self-addressed Gmail smoke email, returned Gmail message/thread ids, and Gmail search found one matching message afterward.
- After live-provider changes, `.venv/bin/python -m pytest` passes 13 tests with 2 FastAPI `on_event` deprecation warnings, and the Playwright smoke test passes.
- `httpx` is now a runtime dependency because `backend/app/services/gmail_import_service.py` imports it for real Gmail OAuth/API calls.

## Inkbox Live Provider State

- The Telegram smoke message was received by the founder; no further Telegram investigation is needed right now.
- Before live Inkbox provisioning, the account API returned no real identities, no mailboxes, and no phone numbers. The previous seeded `inkbox-sales` and `inkbox-investor` rows were local placeholders using `@inkbox.local`.
- `InkboxService` now implements live identity, mailbox, phone-number, email-send, and place-call API calls.
- `ActionTools` now attempts real Inkbox sends/calls when an active role identity has a real mailbox/phone number, and logs whether Inkbox actually accepted the action.
- Internal live-smoke endpoints now exist under `/internal/inkbox/*` for status, provisioning core identities, sending a test email, and placing a test call.
- Current test status after Inkbox live wiring: `.venv/bin/python -m pytest -q` passes 16 tests with the same 2 FastAPI deprecation warnings.
- Live Inkbox provisioning succeeded for both required identities:
  - Sales: `inkbox-sales`, mailbox `inkbox-sales@inkboxmail.com`, active toll-free phone number.
  - Investor: `inkbox-investor`, mailbox `inkbox-investor@inkboxmail.com`, active toll-free phone number.
- Real Inkbox email smoke succeeded from the sales mailbox to the configured Gmail profile address; Inkbox returned `status=sent`, and Gmail search found the message.
- `/ws/inkbox/call-agent` now exists for text-mode Inkbox call smoke tests. It waits for a final caller transcript before speaking, then sends Inkbox's documented TTS chunk shape with `delta` plus a final `done: true` event.
- Real Inkbox call smoke used a temporary Cloudflare tunnel for `client_websocket_url`; Inkbox accepted the call from the sales number to the founder-requested number. Call detail ended as `completed` with `hangup_reason=voicemail`, and Uvicorn logs confirm Inkbox opened the websocket.
- The temporary Cloudflare tunnel was shut down after the call test.
- Final verification after this milestone: `.venv/bin/python -m pytest -q` passes 17 tests; `/health` returns OK; `/internal/inkbox/status` returns the 2 linked identities, 2 mailboxes, and 2 active phone numbers; Playwright operator-console smoke passes.
- On a follow-up founder request, placed another live Inkbox sales call to the founder-requested number. The call completed with `hangup_reason=local`, STT/TTS enabled, and the local app logs confirmed Inkbox connected to `/ws/inkbox/call-agent`. The temporary tunnel was shut down afterward.
- A later no-audio report traced to the app sending outbound TTS as `text` instead of the documented `delta` chunk field. The call websocket also sent an immediate pickup greeting that could collide with the caller's first "Hello?"
- The call websocket was patched to remove the pickup greeting, wait briefly after final caller transcript, stream a `delta` event followed by a `done: true` event, and reply with a short phrase.
- Live verification call `355a3f79-0b25-4335-9dc4-e54649b4bccb` completed with STT/TTS enabled and transcript rows for both remote "Hello?" and local "I can hear you now. Inkbox text to speech is live." This indicates Inkbox accepted and persisted the agent-side TTS response after the fix.
- Latest verification after the audio fix: `.venv/bin/python -m pytest -q` passes 20 tests with 2 FastAPI deprecation warnings; local `/health` and the temporary tunnel `/health` returned OK before the tunnel was shut down.

## PLMBR Sales Flow Notes

- Reference app: `/Users/rishabnandi/PLMBR-frontend`.
- PLMBR unclaimed-provider flow sends a claim email with a `/provider/signup?claim=<provider_uuid>` link, then calls the provider and asks them to verify email/claim the account.
- PLMBR claimed-provider flow does not ask to claim; it sends general booking/login/update help.
- PLMBR currently uses Vapi for calls and Gmail/SES/Azure-style providers for email; this Inkbox app should replace those with Inkbox mail and Inkbox phone for the investor/sales agent flows.
- The PLMBR DB URL was provided and used only as a process environment secret, not written to tracked files.
- PLMBR DB read-only inspection identified the provider sales-agent source of truth:
  - `companyinfo`: provider profiles, claimed flag, email/phone, business name.
  - `users`: provider accounts linked by `provider_id`.
  - `provider_outreach_jobs`: active outreach queue, claimed snapshot, provider email/phone snapshot, job summary, state.
- Production source counts observed: 129,289 `companyinfo` rows, 32 `provider_outreach_jobs` rows, 269 claimed providers, and 129,020 unclaimed providers.
- `PlmbrReplicationService` now imports PLMBR outreach rows into local `contacts`, `threads`, `contact_states`, and action logs.
- `/internal/plmbr/replicate-provider-outreach` exists, and the operator console has a PLMBR Provider Replica panel with an import button.
- Live local PLMBR import processed 32 outreach rows: 8 claimed and 24 unclaimed. The local operator DB now has 32 `plmbr_provider_replicated` action logs and 31 PLMBR-sourced threads.
- Replicated unclaimed providers enter a sales claim-account flow: claim-link email plus queued Inkbox sales call. Replicated claimed providers enter a general sales-update flow without a claim ask.
- Inbound investor email now auto-replies through the investor track and CCs the founder. Personal-domain emails can be routed as investor when the text contains investor signals such as "investor," "investing," or "fundraise."
- `.gitignore` now excludes `.env`, `.venv`, local DB files, test output, dependency folders, and caches before GitHub publishing.
- Latest verification before publish: `.venv/bin/python -m pytest -q` passes 25 tests with 2 FastAPI deprecation warnings; Playwright operator-console smoke passes; `/health` returns OK; `/internal/inkbox/status` returns 2 identities, 2 mailboxes, and 2 phone numbers; a tracked-file secret scan found no PLMBR DB URL or provider credential values.
- GitHub publishing was initialized on local `main` and pushed to `https://github.com/RshieRish/plmbr-talk-good-boy.git`.

## Local Demo Verification

- The local demo server remains the detached `screen` session `inkbox_operator` at `http://127.0.0.1:8000`.
- Fresh local server checks passed for `/health`, read APIs, settings, and `/internal/inkbox/status`.
- Current local UI data shown in the browser: 37 contacts, 37 threads, 0 founder asks, and 100 rendered log rows from the capped log API.
- Inkbox status check returned `status=ok`, 2 identities, 2 mailboxes, and 2 phone numbers.
- A safe browser-click E2E check of the PLMBR Provider Replica button returned HTTP 200, imported 32 PLMBR outreach rows, and rendered `ok / 32 imported / 8 claimed / 24 unclaimed` in the PLMBR panel.
- Safe live-action guard checks blocked a test email without a real recipient and a test call without a phone number, so the verification pass did not send a new real email or place a new real call.
- Fixed operator-console mobile overflow by wrapping long row/log text and allowing headings/titles to wrap.
- Latest verification after the CSS fix: `pytest -q` passed 25 tests with 2 FastAPI deprecation warnings; Playwright operator-console smoke passed 1 test; desktop and mobile browser checks rendered 7 panels, no console errors, and no horizontal overflow; recent Uvicorn logs showed no 4xx/5xx/error/traceback lines.

## Operator Button Feedback

- Button report investigation found the safe frontend buttons were sending requests and updating data, but there was no visible action feedback in the UI, which made them look dead during demo use.
- The operator console now has `#operator-status` with `aria-live` feedback.
- Button actions now disable the clicked button while the request is in flight and then render either a success/result status or an error message.
- Safe browser verification confirmed Refresh, Pause, Resume, Manual mode, and PLMBR Provider Replica import all return 200 and display visible status messages. Real Follow up and Call buttons were not clicked during this verification to avoid sending live Inkbox outreach.
- Latest tests after this fix: Playwright operator-console smoke passes 2 tests, and `pytest -q` passes 25 tests with 2 FastAPI deprecation warnings.

## Soldwithsweeney Investor Reply Fix

- 2026-04-13 19:37 EDT: The soldwithsweeney investment email was present locally, but its prior Inkbox reply attempt had `provider_error`, so a failed local outbound row was suppressing retries.
- Gmail backfill auto-processing now retries after failed provider sends and still skips when a successful outbound reply exists.
- `/internal/import-real-gmail-history` now serializes nested auto-process action logs before returning JSON.
- Live Inkbox email sends now filter `.local` placeholder CC addresses out of the provider payload while keeping the original CC list in local audit history.
- Investor follow-up and hard-pass intro-ask CC behavior now reads the saved operator email from `UserConfig` when it is a real email.
- The local operator settings founder CC email was updated to `rishierish@plmbr.app`, matching the PLMBR recipient on the soldwithsweeney investment email.
- Retried only the existing soldwithsweeney investment message. Gmail backfill skipped the duplicate import, auto-processed 1 message, and Inkbox accepted the real investor reply from `inkbox-investor@inkboxmail.com` to `soldwithsweeneyfordeployment@gmail.com` with CC `rishierish@plmbr.app`.
- Inkbox returned `status=sent`, message id `4c56dde0-8ee7-4025-9c21-d1ca96991e38`, and thread id `e435ffb4-a2b1-4009-a92c-0819243fa86c`; the local outbound row is message id 21 and action log id 251.
- A second duplicate-check run for that exact same message skipped the duplicate and auto-processed 0 messages; investor send-log count stayed unchanged at 2, so the successful retry does not trigger a second live email.
- Latest verification for this milestone: `.venv/bin/pytest -q` passed 32 tests with 2 FastAPI deprecation warnings; Playwright operator-console smoke passed 2 tests; `/health` returned OK from the restarted local server; `/api/action-logs` shows the soldwithsweeney investor send with `inkbox_live_sent=true`.

## Real PLMBR Demo Call Button

- 2026-04-13 19:49 EDT: Added a real PLMBR provider demo flow behind a UI button labeled `Demo Call`. The button label is for demo operation, but the backend route is a live-action route.
- `PlmbrDemoCallService` upserts `rishabnandi@gmail.com` as an unclaimed PLMBR provider, places the Inkbox sales call first, and only sends the claim-link email if Inkbox reports `inkbox_live_placed=true`.
- The demo flow uses the sales Inkbox identity, sends to `rishabnandi@gmail.com`, defaults the provider phone to the previously confirmed `9788720080`, and creates a PLMBR-style claim link at `https://www.plmbr.app/provider/signup?claim=<provider_uuid>`.
- The flow sends a live Telegram confirmation after the call/email decision, so Telegram is exercised as part of the same provider flow.
- `/ws/inkbox/call-agent?script=plmbr_claim` now speaks a PLMBR provider-claim line instead of the generic TTS smoke line.
- Operator console now includes the `Demo Call` button with visible result feedback; Playwright intercept coverage can click it safely without placing a real call.
- Ran the real provider flow once with a temporary Cloudflare tunnel and client websocket URL. Inkbox accepted a real outbound sales call from `+18777430210` to `+19788720080` with call id `37189e7d-050e-43fa-866e-8fecae437248`.
- The claim email was sent only after the call was accepted. Inkbox accepted the email from `inkbox-sales@inkboxmail.com` to `rishabnandi@gmail.com`, subject `Claim your PLMBR provider account`, with message id `5a3e6955-dc30-4681-bdc9-4f4e251b3db8`.
- The claim link sent in the email was `https://www.plmbr.app/provider/signup?claim=a05ce655-9923-51c2-bdc6-35d77ba73ccc`.
- The same flow sent a live Telegram confirmation; Telegram returned `ok=true` with private message id 7.
- Inkbox call-detail verification returned `status=completed`, `hangup_reason=voicemail`, `use_inkbox_tts=true`, and `use_inkbox_stt=true`; transcript rows were empty because the call hit voicemail.
- Inkbox mail-detail verification returned HTTP 200 and `status=sent` for the claim email. Gmail API search on the connected Gmail account did not find that exact claim email, likely because the connected mailbox is not the `rishabnandi@gmail.com` inbox or delivery/indexing had not landed there yet.
- The `Demo Call` route now infers the call-agent websocket URL when the app is opened over HTTPS, and a detached `screen` tunnel is running at `https://palestinian-musician-postings-glass.trycloudflare.com` so the UI button can run the real call-agent script.
- Verification at this milestone: `.venv/bin/pytest -q` passed 35 tests with 2 FastAPI deprecation warnings; Playwright operator-console smoke passed 2 tests; local `/health` and tunnel `/health` returned OK.
