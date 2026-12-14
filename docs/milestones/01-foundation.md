# 01 — Project foundation

Implemented and locally validated on 2026-12-14. Owner review pending.

- [x] Compose starts PostgreSQL 17 and SQL returns waitlify.
- [x] Initial UUID user migration applies and Django reports no model drift.
- [x] Django and Vite start on loopback 8001 and 5173.
- [x] Direct and proxied GET /api/health/ return 200 and `{"status":"ok"}`.
- [x] Swagger and OpenAPI return 200 through Vite. Schema validation passes.
- [x] Ruff lint and formatting, Django checks and 11 pytest tests pass.
- [x] Clean npm install, Prettier, ESLint, strict TypeScript, 12 Vitest tests and production build pass.
- [x] CI workflow, README, agent guide, architecture, ERD, ADR and draft article included.
- [ ] Hosted CI pending verification on the PR.
- [ ] Owner decision on recommended MIT license. No license granted yet.
- [ ] Manual browser and assistive technology checks unverified.

See [setup and checks](../../README.md). Local runtime versions were Python 3.12 and Node 26. CI uses Node 24. Live HTTP checks and mocked component tests do not constitute browser automation. Authentication flows remain outside this milestone.
