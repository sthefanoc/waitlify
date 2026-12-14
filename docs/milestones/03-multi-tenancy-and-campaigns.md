# 03 — Multi-tenancy and campaign management

Implemented and validated locally on 2026-12-14. Owner review pending.

## Scope

One authenticated account owns each campaign in a shared PostgreSQL table. See the [ownership decision](../decisions/0003-campaign-ownership.md), [contract](../api/campaigns.md) and [draft article](../../blog/03-django-multi-tenancy-campaign-management.md). Activation is a private state change. No public pages, workspaces, lead collection or payment behavior.

## Acceptance checks

- [x] Campaign migration applies and Django detects no drift. PostgreSQL rejects invalid slugs, blank names and unknown states. Concurrent requests for one slug yield one 201 and one 400.
- [x] Session and CSRF checks, owner-scoped UUID reads and mutations, strict input, lifecycle, search, filtering and pagination pass automated tests.
- [x] Protected React list, create, detail and edit routes include loading, empty, validation, error and delete confirmation states.
- [x] README API checks including Ruff, Django checks, migration, schema validation and 169 pytest tests pass.
- [x] Clean npm install, Prettier, ESLint, 128 Vitest tests, strict TypeScript and production build pass.
- [x] Live Chrome with separate sessions at 1280×800 and 375×800. Created a campaign in each, verified counts, searched for the other slug and sent cross-owner GET, PATCH and DELETE in both directions. All six returned 404. Each owner edited name and date, activated, paused, archived, restored and deleted their campaign. Direct and proxied health returned 200.
- [ ] Hosted API and web results are tracked on the pull request.
- [ ] Manual assistive technology review and owner approval remain outstanding.
