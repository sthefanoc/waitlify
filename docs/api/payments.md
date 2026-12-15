# Stripe sandbox contract and recovery

The generated contract is available at `/api/schema/`. All paths below are relative to `/api/`.

| Method and route | Contract |
| --- | --- |
| GET campaigns/{id}/payments/ | Owner session. Refresh connection (unlinked, restricted or ready) and read price or null. |
| POST campaigns/{id}/payments/ | Owner session and CSRF. Create or reuse account and issue a hosted onboarding URL. A missing test configuration or provider error returns 503. |
| PUT campaigns/{id}/payments/ | Owner session and CSRF. Send `{"price":{"amount":500,"currency":"usd"}}` or `{"price":null}` for free. Returns 204, 400 on invalid price, 409 if ineligible. Other owners get 404. |
| POST public/campaigns/{slug}/{key}/registrations/ | On paid pages echo the public price and supply token along with [registration fields](registrations.md). 201 returns url or null while recovering. Free pages retain 202. A mismatch, duplicate without the matching token, full or restricted campaign returns 409. |
| POST public/payment/ | Anonymous JSON with token and optional resume boolean. Returns state and nullable url. Unknown token gives 404. Limited to 30 requests per minute per IP. |
| POST stripe/webhook/ | Raw [signed](https://docs.stripe.com/webhooks/signature) Connect snapshot events. Missing configuration gives 503, bad signature gives 400, acknowledged or ignored gives 204. |

Use integer USD or EUR cents from 50, or whole JPY from 100, up to 999999 minor units. These product limits can be stricter than [Stripe currency rules](https://docs.stripe.com/currencies). The amount and seller always come from locked server data. Generate 32 random bytes as 64 lowercase hex characters for each new attempt. Keep the token private in the original tab. Only its SHA-256 digest persists. Never put it in a URL or log. A same-token retry for the same pending email can resume the session while the quote is current. Use the lookup for an earlier quote. Lost tab access requires waiting for expiry or contacting the organizer.

## Operations

Subscribe to [Connect events](https://docs.stripe.com/connect/webhooks) for account.updated, account.application.deauthorized, checkout.session.completed, checkout.session.expired, charge.refunded and charge.dispute.created. Configure snapshot delivery. Preserve raw bytes and synchronize clocks. Event IDs and due changes commit together. Unknown events and live deliveries cannot grant a reservation. Card declines can be retried in the same open session. Cancelling returns to the app without releasing the seat. A verified unpaid expiration removes the pending lead and answers. Start a fresh registration with a fresh token after expired or failed. Paid creates one confirmation. Refunded and disputed suspend reporting and launch eligibility.

Run one beat scheduler plus workers. Every 30 seconds the task leases up to 50 due payments individually and refreshes up to ten stale connections. Pending reads normally repeat after a minute, provider errors after two minutes and paid checks daily. Recover a lost create response with the [same idempotency key](https://docs.stripe.com/api/idempotent_requests) for less than two hours. After an additional two-minute grace period, scan the account's bounded creation window for the payment UUID before declaring failure. No fresh charge is attempted during this scan.

Investigate pending rows older than three hours or persistent overdue work. Check credentials, account authorization, Redis, beat, worker and Dashboard event delivery. Restore access and allow reconciliation to run. Compare session, account, currency, amount and intent in the sandbox Dashboard if a mismatch persists. Do not mark paid from the redirect or clear a hold solely on elapsed time. Deauthorization disables new paid reservations. Existing attempts can require manual provider support if reads remain impossible. Disable paid settings to accept new free registrations. Campaign deletion is blocked while a pending lead exists. Never paste payloads, credentials or links into tickets.
