# Inkbox Operator

FastAPI application for the Inkbox Operator hackathon build.

## Run Locally

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
DATABASE_URL=sqlite:///./inkbox_operator.db .venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`.

To import PLMBR provider outreach data into the local operator DB, run the server with `PLMBR_DATABASE_URL` set in the process environment. Do not commit that value.

## Verify

```bash
.venv/bin/python -m pytest
NODE_PATH=/Users/rishabnandi/.npm/_npx/dc432ddbb3e0bdd9/node_modules npx --yes -p @playwright/test@1.40.0 playwright test tests/playwright_smoke.spec.js --reporter=line
```

The Playwright command is pinned to `1.40.0` because that browser cache is already available on this machine.

## Live Provider Smoke Tests

These commands use real credentials from `.env`.

```bash
curl -X POST http://127.0.0.1:8000/internal/import-real-gmail-history \
  -H 'Content-Type: application/json' \
  -d '{"query":"in:anywhere newer_than:30d","max_results":5}'

curl -X POST http://127.0.0.1:8000/internal/send-real-gmail-test \
  -H 'Content-Type: application/json' \
  -d '{"subject":"Inkbox Operator live Gmail smoke test","body":"Inkbox Operator live Gmail smoke test from the local app."}'

curl -X POST http://127.0.0.1:8000/internal/send-real-telegram-test \
  -H 'Content-Type: application/json' \
  -d '{"text":"Inkbox Operator live Telegram smoke test."}'

curl -X POST http://127.0.0.1:8000/internal/plmbr/replicate-provider-outreach \
  -H 'Content-Type: application/json' \
  -d '{"limit":50,"include_claimed":true,"include_unclaimed":true}'
```

The Gmail send endpoint defaults to a self-addressed message from the authenticated Gmail profile when `to` is omitted.

## Included Behaviors

- Gmail historical backfill with contacts, aliases, clusters, states, summaries, and logs.
- Real Gmail OAuth/API backfill and self-addressed send smoke.
- Real Telegram bot API send smoke.
- Two Inkbox identities: investor and sales.
- Real Inkbox email and call placement through the active role identity.
- Inkbox call-agent websocket for text-mode STT/TTS call smoke tests.
- Investor CC behavior for outbound investor email.
- Inbound investor auto-reply from the Inkbox investor identity, including personal-email investor signals such as "investor" or "fundraise."
- Investor no-response follow-up cadence.
- Hard-pass suppression with exactly one graceful intro ask.
- Sales follow-up behavior without founder CC by default.
- PLMBR provider outreach replication from `companyinfo` and `provider_outreach_jobs` into local sales contacts, threads, and contact state.
- Unclaimed PLMBR provider flow: claim-link email plus call queue.
- Claimed PLMBR provider flow: general sales update without claim ask.
- Telegram founder commands and blocked-question reply mapping.
- Alias resolution, conversation clustering, search-before-send, no-response tasks, action logs, quiet hours, emergency stop, and operator console.
