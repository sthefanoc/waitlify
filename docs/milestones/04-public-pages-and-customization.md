# 04 — Public pages and customization

Implemented and locally verified on 2026-12-14. Owner review pending.

See the [API](../api/campaigns.md), [publication decision](../decisions/0004-public-pages.md) and [draft article](../../blog/04-public-campaign-pages-and-customization.md).

- [x] Existing campaigns remain private. Explicit publication requires active status. PostgreSQL enforces publication, palette and required copy constraints.
- [x] Session and CSRF management remains owner scoped. Anonymous reads expose only page settings and the optional date. Tests cover validation, denial, revocation, rename, deletion and slug reuse.
- [x] Protected editor and responsive preview share the public renderer. Fixed themes, plain text, clipboard action, UTC timer and unavailable states implemented.
- [x] README API checks passed including Ruff, migrations, Django checks, validated OpenAPI and 188 PostgreSQL tests.
- [x] Clean npm install, Prettier, ESLint, 135 Vitest tests, strict TypeScript and production build passed.
- [x] Local Playwright in Chrome with two independent owners and an anonymous visitor. Both 1280×800 and 375×800 passed creation, cross-owner GET and PATCH denial, customization, reload, publication, clipboard, countdown, horizontal fit, unpublish, fresh link and pause checks. No auth requests from the visitor. Direct and proxied health returned 200.
- [ ] Hosted API and web checks tracked on the PR.
- [ ] Manual assistive technology testing and owner approval pending.

No signups, questionnaires or payments. Already loaded content can remain visible after revocation.
