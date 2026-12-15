# 09 — Stripe Connect and payment processing

Implemented for sandbox use on 2026-12-15. Provider validation and owner review pending. See [ADR 0009](../decisions/0009-stripe-connect.md), [contract](../api/payments.md) and [draft article](../../blog/09-stripe-connect-and-payment-processing.md).

- [x] Verify PR #8 merged at dfb6d75 and branch from staging.
- [x] Exercise owner scope, CSRF, onboarding link reuse, account restrictions and disconnect races with a mocked provider.
- [x] Verify strict currency limits, stale pricing, transactional last-seat contention, private retries and free compatibility.
- [x] Check signed delivery, invalid signatures, replay, stale responses, missed events, outages, expiration, refunds, disputes and retention.
- [x] Verify dashboard controls, price display, pending, cancellation, confirmation and retry using Vitest.
- [x] Run README quality checks including migrations and OpenAPI. PostgreSQL pytest passed 273 tests and Vitest passed 155.
- [x] Build the worker image. Run an isolated PostgreSQL smoke check with two authenticated sessions, an anonymous registration, mocked provider, signed event, local Redis, a Celery worker and one Mailpit receipt.
- [ ] Exercise real sandbox onboarding, direct Checkout, declines, refunds, disputes, disconnect and CLI forwarding. No credentials or Stripe CLI available. No external accounts created.
- [ ] Owner review and manual hosted browser walkthrough.

Hosted checks are recorded on the pull request. No live payments, subscriptions, quotas or domain changes.
