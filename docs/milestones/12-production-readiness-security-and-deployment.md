# 12 Production readiness, security and deployment

Candidate for staging review. Live release remains gated. See [operations](../operations.md), [cost decision](../decisions/0012-release.md) and [API changes](../api/operations.md).

## Acceptance and product audit

- [x] 01 Build a single non-root release image, migrate an isolated PostgreSQL database, restore its dump into a second database and check readiness through local Caddy TLS. CI runs the browser and release checks. No automatic deployment.
- [x] 02–03 Exercise independent browser sessions and foreign campaign, analytics, domains and payment settings denial. Preserve CSRF, exact hosts, same-origin requests without CORS and host-only cookies. Production enforces secure cookies and a trusted single proxy.
- [x] 04–05 Activate and publish, save a custom question and serve it from a managed alias. Axe checks critical violations on the visitor form only.
- [x] 06–07 Submit a consented answer, inspect analytics and CSV. Keep duplicate privacy, capacity locks, approximate registration throttles and the 180-day purge. Exports remain an owner responsibility.
- [x] 08 Verify confirmation in local Mailpit with Celery and Redis. Monitor overdue jobs and preserve ambiguous SMTP outcomes for operator review.
- [x] 09–10 Check unavailable Connect and Billing, rejection of unlinked pricing and Free custom domains. Existing provider simulations cover signature checks, duplicate events, reconciliation and quotas. Keep separate signing secrets and test-only clients.
- [x] 11 Bound repeated managed claims, deny unknown certificate requests and revoke authorization on unpublication. Preserve expiring DNS leases. Test SNI mismatch locally.
- [x] 12 Local Ruff, Django checks, migration drift, migration, OpenAPI validation, 309 pytest tests, Prettier, ESLint, 160 Vitest tests, TypeScript/Vite and Chromium passed. npm audit and pip-audit of pinned requirements reported no known issues after upgrading dnspython. Deployment checks retain W005 and W021. Hosted CI status belongs to the PR.

## Outstanding gates

- [ ] Real Stripe sandbox onboarding, checkout, declines, refunds, disputes, disconnect, CLI replay, subscriptions, failed renewal, invoice recovery and portal cancellation.
- [ ] Public DNS, real ACME issuance and renewal, staging rollback, off-site recovery timing, secret rotation, SMTP authentication, suppression and alert delivery. No live resources modified.
- [ ] Manual screen reader, keyboard and multi-browser review, sustained load, abuse controls against multiple accounts, image scanning, log redaction review across third-party processes and owner approval.
