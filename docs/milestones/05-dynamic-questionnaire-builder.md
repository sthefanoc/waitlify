# 05 — Dynamic questionnaire builder

Implemented on 2026-12-14. Owner review pending.

- [x] Create, edit, remove and reorder five question kinds with a keyboard.
- [x] Validate strict configuration, limits, defaults and type replacement.
- [x] Exercise concurrent writes, rollback and deferred uniqueness on PostgreSQL.
- [x] Deny anonymous management, CSRF failures and foreign access.
- [x] Check public field allowlist and revocation.
- [x] Verify two signed-in owners and an anonymous visitor in Chrome at 1280 and 375 pixels. Check save, reload, edits, keyboard movement, deletion of an unsaved row, publication, disabled fields, horizontal overflow and revocation.
- [ ] Owner review and publication of the draft article remain with the maintainer.

See [API](../api/questionnaires.md), [ADR](../decisions/0005-questionnaires.md) and [article](../../blog/05-dynamic-questionnaire-builder.md). Hosted CI status belongs to the pull request. No lead or answer collection is included.
