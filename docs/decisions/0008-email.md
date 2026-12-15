# 0008 — Committed delivery intents and explicit launch schedules

Accepted for Milestone 08.

## Context

The public date is optional and date-only. Existing permission covers waitlist administration. Neither establishes permission or a precise time for promotion. SMTP has no atomic commit with PostgreSQL.

## Decision

Use a separate owner-selected instant, independent of the countdown. Require a separate optional checkbox, exclude historical rows and preserve unsubscribe until the lead is removed. Use public branding only. Store one delivery per lead and kind in the signup or launch transaction. Poll committed rows with Celery Beat. Keep Redis broker traffic independent of shared throttle storage. Check eligibility again under lock before sending. Bind queued password resets to a keyed account fingerprint and generate links in the worker.

## Alternatives and consequences

Automatic midnight delivery could surprise owners. Publishing only from an on-commit callback leaves a crash window. Polling adds latency but recovers from missed ticks. A committed sending claim avoids blind replay at the cost of potentially missing a message after an interruption. Locks through SMTP serialize conflicting edits and can delay signup for that campaign. The five-second socket timeout limits individual waits. Expansion materializes an audience in memory. Measure contention and audience size before increasing throughput. Opt-in is self-reported and does not verify mailbox ownership. See [operations](../api/email.md).
