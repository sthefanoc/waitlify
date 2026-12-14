# 06 · Lead registration and data protection

Implementation and local validation complete. See the [contract](../api/registrations.md), [decision](../decisions/0006-registration.md) and [draft article](../../blog/06-lead-registration-and-data-protection.md).

- [x] Only active, explicitly published links accept submissions. Revocation invalidates loaded forms.
- [x] Require consent, validate identity and all five question kinds, reject stale, repeated and foreign references and support optional or empty questionnaires.
- [x] Preserve original question order, definition, options and values independently of later edits and deletion.
- [x] Race two independent PostgreSQL connections for one place and for one normalized address. Verify rollback, first-write semantics and generic receipts.
- [x] Configure owner-only capacity. Limit payload and request rate. Test hard deletion and retention.
- [x] Validate migrations, system checks, OpenAPI, Ruff and 241 API tests. Clean npm install, formatting, lint, 145 web tests, TypeScript and production build passed.
- [x] Playwright with Chrome, two authenticated owners and isolated anonymous contexts at 1280×800 and 375×800. Created and published through owner API sessions. Checked cross-owner capacity denial, all five controls, keyboard submission, horizontal fit, retry, full and revoked states and campaign cleanup. Both health routes returned 200.
- [ ] Hosted checks tracked on the PR. Screen reader testing and owner approval pending.
- [ ] Deployment must schedule the daily purge, provide a removal contact and configure proxy limits.

The milestone excludes lead browsing, exports, analytics, emails, payments and subscriptions.
