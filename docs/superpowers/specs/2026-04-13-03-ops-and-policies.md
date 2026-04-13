# Inkbox Operator — Ops, Policies, and Missing-Parts Check

## 1. Purpose

This spec ensures no critical behavioral detail is skipped.

## 2. Must-have behaviors

The build must include all of these:

- two Inkbox identities
- Gmail historical backfill before autonomous go-live
- future Inkbox email conversations
- investor emails always CC founder
- sales emails autonomous by default
- Telegram blocked-question handling
- Telegram founder command execution
- investor no-response automatic follow-up
- no standard follow-up after investor hard no
- one graceful intro ask after investor hard no
- no second intro ask
- search prior history before every major action
- alias resolution
- conversation clusters
- no-response scheduler
- action logging
- dashboard visibility
- emergency stop
- quiet hours

## 3. Investor policy details

### Hard no / hard pass
Mandatory flow:
1. classify hard no
2. mark hard-pass
3. suppress standard follow-ups
4. send one intro ask
5. mark intro ask sent
6. never ask again automatically

### Soft no
- do not classify as hard-pass
- can enter nurture state
- no immediate intro ask
- future follow-up allowed based on nurture policy

### No reply
- follow up automatically
- use lighter cadence than sales
- check history first

## 4. Sales policy details

### No reply
- follow up automatically
- call sooner than investor track if policy recommends
- use sales-specific cadence

### Meetings
- can send demo link
- can propose times
- can call to move to demo

## 5. Founder Telegram policy

The founder must be able to:
- ask for status updates
- ask for a summary
- ask what needs attention
- tell the system to email someone
- tell the system to follow up with someone
- tell the system to pause or resume someone
- tell the system to send a calendar link
- tell the system to call someone

The founder must also receive:
- blocked question prompts
- command confirmations
- summary output when requested

## 6. Quiet hours

Quiet hours must be configurable.

Rules:
- autonomous sends/calls should not happen during quiet hours unless founder explicitly overrides
- founder summaries and blocked-question prompts are still allowed

## 7. Emergency stop

Emergency stop must:
- halt autonomous sends
- halt autonomous calls
- not prevent founder from viewing state
- not prevent founder from issuing explicit manual commands if policy allows

## 8. Historical sync requirements

Before autonomous mode is trusted:
- run Gmail backfill
- build aliases
- build clusters
- mark known passes
- mark known decks
- mark known meetings
- generate initial summaries

Optional but recommended:
- periodic Gmail sync after launch to catch out-of-band founder mailbox activity

## 9. Demo checklist

### Demo 1 — Investor no-response
- investor thread becomes stale
- system follows up automatically
- founder CC visible
- logs visible

### Demo 2 — Investor hard no
- hard no classified
- standard follow-up suppressed
- intro ask sent once
- state updated
- logs visible

### Demo 3 — Sales/provider stale thread
- stale sales thread detected
- follow-up or call executed
- state/log visible

### Demo 4 — Founder Telegram command
- founder sends “email Emily the deck”
- system resolves Emily
- sends email from investor identity
- CCs founder
- confirms in Telegram
- logs visible

### Demo 5 — Alternate email continuity
- inbound reply comes from alias/new address
- system links to same cluster
- loads prior context
- continues correctly

## 10. Common failure modes to avoid

- relying only on raw thread ID
- forgetting founder CC on investor emails
- sending repeated intro asks
- following up after hard-pass
- ignoring historical Gmail memory
- not logging Telegram commands
- not surfacing stale threads clearly
- not differentiating investor vs sales cadence