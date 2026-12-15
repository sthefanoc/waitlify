# Billing API

GET /api/billing/ requires a session. It returns plan, plans (Free and Pro limits), used (active and leads), status, nullable ends and grace timestamps, cancel and portal booleans. Remaining allowance is max(limit minus usage, 0). No provider identifiers are exposed.

POST /api/billing/ requires the same session and X-CSRFToken. Send JSON {"action":"checkout"} or {"action":"portal"}. Only the action is used. The response contains a temporary hosted url. Errors include 400 for invalid action, 403 for authentication or CSRF, 409 for an existing subscription and 503 for unavailable configuration or provider. Return navigation grants nothing.

POST /api/billing/webhook/ requires the Stripe-Signature header over the original bytes within 300 seconds. Platform test events only. Returns 204 for queued, duplicate or irrelevant notices, 400 for invalid signatures or prohibited contexts and 503 for missing secret or broker failure. Resend after failure. Periodic reconciliation repairs missed deliveries.

Activation PATCH returns 400 with a status field at quota. Public registration returns the existing 409 full response at the lead limit, without revealing the owner's plan. Pending reservations count. Existing payment retries retain their original checks. See /api/docs/ for generated schemas.
