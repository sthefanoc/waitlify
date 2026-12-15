# 10 Subscription plans and feature quotas

Sandbox implementation, pending provider validation and owner review. See [ADR 0010](../decisions/0010-billing.md), the [contract](../api/billing.md) and [draft](../../blog/10-subscription-plans-and-feature-quotas.md).

- [x] Verify PR #9 merged into staging at 81abc1f.
- [x] Preserve existing owner data with lazy Free access. Keep Connect separate.
- [x] Exercise two authenticated sessions, CSRF, hosted link creation with mocks, price checks, retry and portal isolation.
- [x] Exercise concurrent last-slot activation and registration across campaigns on PostgreSQL.
- [x] Verify signed replay, queue failure, grace, renewal, expiration, cancellation and reconciliation against synthetic state.
- [x] Run frontend comparison, usage, upgrade and recovery tests. Run README checks including migrations and OpenAPI.
- [x] Exercise isolated Redis, Celery, mocked billing refresh and local Mailpit receipt.
- [ ] Review hosted CI results on the PR and obtain owner review.
- [ ] Verify hosted subscription purchase, renewal failure, invoice payment, portal cancellation and CLI forwarding with test credentials. No local keys or CLI available.
- [ ] Carry forward milestone 09 sandbox onboarding, direct checkout, declines, refunds, disputes, disconnect, CLI and browser walkthrough. No external accounts created.
