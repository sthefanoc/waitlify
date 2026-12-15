# Published waitlist registrations

GET the [published page](campaigns.md) first. POST UTF-8 JSON to `/api/public/campaigns/{slug}/{public_key}/registrations/` without credentials. Only an active publication with that slug and key qualifies. Launch dates only affect presentation.

| Field | Contract |
| --- | --- |
| name | Trimmed plain text, 1–120 characters, no angle brackets |
| email | Valid ASCII email up to 254 characters, trimmed and lowercased |
| consent | Literal true for the version 2 waitlist purpose and receipt |
| launch_opt_in | Optional JSON boolean, default false, for one launch announcement |
| revision | Current 64-character lowercase SHA-256 digest from the page |
| answers | Array of up to 25 objects with only question (public UUID string) and value. Use an empty array for no answers. |

Omit unanswered optional questions. Send each required question once. Unknown properties or references, duplicate references and foreign questions fail. Short and long text must be nonblank and fit max_length before trimming (at most 200 and 2,000 respectively). Single choice takes an exact option string. Multiple choice takes a nonempty list of distinct exact strings. Boolean accepts JSON true or false. The server derives all snapshot fields.

| HTTP | Meaning |
| --- | --- |
| 202 | `{"detail":"accepted"}` for a new or existing address. The first valid record wins, including its consent time. |
| 400 | Invalid fields, answers or JSON. Correct and retry. |
| 404 | Publication unavailable. |
| 409 | detail is `stale` (reload and review) or `full` (no capacity). Both apply equally to retries. |
| 413 / 415 | Exceeds 256 KiB or requires JSON. |
| 429 | Wait for Retry-After. Default 20 attempts per client IP per minute across workers. |

## Operating policy

New registrations use version 2. See [email eligibility](email.md). Historical consent version 1 covers sharing the name, address and submitted answers with the organizer for this waitlist only. It provides no marketing permission or proof of mailbox ownership. Collect only necessary information and provide organizer contact details. The registration stores no IP or user agent. Keep request bodies, SQL parameters and personal fields out of logs and error reporting. Disable debug, require HTTPS, restrict database access and protect storage and backups. Fields are readable by database operators.

Each row is active until hard deletion. Revoking publication stops collection but retains existing records. Run Celery Beat for the daily purge and monitor failures. Records become eligible at 180 days from consent. For earlier removal the organizer should privately verify mailbox control and campaign ownership with support. An authorized operator should locate the campaign through `Campaign.objects.for_owner(verified_owner).get(pk=campaign_id)`, then delete the matching lead via its related manager using the canonical address. Avoid entering identifiers into command history. Deletion cascades to answers, releases capacity and allows fresh registration. Campaign or account deletion cascades too. Expire backups under a bounded policy and reapply removals after restores.

Enforce body limits before Django at the proxy, configure trusted proxy counts, and add shared edge throttling for multiple workers. Local throttling is best effort. Responses limit direct enumeration. Timing, mailbox impersonation and distributed submissions remain risks.
