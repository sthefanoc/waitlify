# 11 Subdomains and custom domains

Application implementation with local validation. See [ADR 0011](../decisions/0011-domains.md), [API](../api/domains.md) and [draft article](../../blog/11-subdomains-and-custom-domains.md).

- [x] Confirm PR #10 merged into staging at 3c1fa5f. Apply campaigns migration 0005 without rewriting publications.
- [x] Exercise owner isolation, CSRF, normalization, permanent managed retirement, simultaneous claims and the final account slot on PostgreSQL.
- [x] Exercise simulated DNS proof, competing claims, revocation, expiry, reassignment, stale submissions and downgrade fallback.
- [x] Check dashboard actions, conflict feedback, DNS instructions, plan prompts and canonical paid handoff in Vitest.
- [x] Verify a loopback page, JS and CSS, anonymous registration and cross-campaign denial with two authenticated owner sessions, local PostgreSQL, Redis, Celery and Mailpit.
- [x] Run README checks including schema validation and frontend build. Hosted CI results are tracked on the PR.
- [ ] Verify real DNS propagation, ingress, certificate issuance, renewal and failure recovery with authorization. No external infrastructure changes.
- [ ] Complete manual browser and assistive technology walkthrough and owner review.
- [ ] Carry forward Milestone 09 Stripe sandbox onboarding, direct Checkout, declines, refunds, disputes, disconnect and CLI forwarding.
- [ ] Carry forward Milestone 10 hosted subscription purchase, renewal failure, invoice payment, portal cancellation and CLI forwarding. No provider payments or accounts used.
