# 07 — Lead dashboard, export and analytics

Implemented and verified locally on 2026-12-14. Owner review pending. See [API](../api/leads.md), [ADR](../decisions/0007-lead-reporting.md) and [draft article](../../blog/07-lead-dashboard-export-and-analytics.md).

- [x] Verify PR #6 merged into staging at a1a0b91.
- [x] Deny anonymous and cross-owner reports and enforce export CSRF.
- [x] Search, sort, filter by UTC dates and exact historical version, page across tied timestamps.
- [x] Display original answers after revisions and removal. Count retained leads, capacity, daily activity, false and multi-select responses. Exclude purged registrations.
- [x] Validate no-store, formula protection, JSON history, UTF-8 and matching CSV rows.
- [x] Check query counts with 222 leads and compare PostgreSQL plans on temporary 20,000-row tables. See the article for observations.
- [x] Run README checks including migrations and schema validation, 246 backend tests and 148 web tests.
- [x] Use Playwright with Chrome at 1280 and 375 px. Register and authenticate two owners through the API, publish one campaign each and submit anonymous browser registrations before and after a questionnaire edit. Remove questions, inspect earlier history, check horizontal fit and parse both filtered CSV downloads. Verify bidirectional 404s on all four endpoints.
- [ ] Owner review. Hosted checks are tracked on the pull request.

Production traffic, assistive technologies and spreadsheet application compatibility have not been benchmarked or certified. Downloads remain subject to organizer disposal. No later milestone functionality is included.
