# 08 — Celery-based email workflows

Implemented locally on 2026-12-15. Owner review pending. See the [contract](../api/email.md), [decision](../decisions/0008-email.md) and [draft](../../blog/08-celery-based-email-workflows.md).

- [x] Commit a single receipt with a new lead. Roll back together and preserve duplicate semantics.
- [x] Schedule, replace and cancel one owner-authorized announcement. Exclude historical, unsubscribed, expired and deleted recipients.
- [x] Queue password resets, share throttle counters and schedule the retention command.
- [x] Exercise interruption handling, bounded retries, generic errors and dashboard status.
- [x] Run README checks with PostgreSQL. 257 backend and 151 web tests passed. Schema validation and migration checks passed.
- [x] Use independent sessions against running Django, Redis, Celery Beat, worker and Mailpit. Inspect both MIME alternatives, duplicate handling and cross-owner denials. Interrupt broker and SMTP, then confirm recovery and suppression.
- [ ] Observe a natural 03:00 UTC purge. Tests invoke the purge task directly.
- [ ] Owner review and manual browser accessibility review.

Hosted checks are tracked on the pull request. No external mail or production validation.
