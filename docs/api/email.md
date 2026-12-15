# Campaign email and operations

Use GET or PUT on `/api/campaigns/{id}/email/` with a session. PUT also requires the current CSRF header. Other owners see 404. Send exactly `{"notify_at":"2030-06-10T14:00:00Z"}` to schedule or replace a future time, or `{"notify_at":null}` to cancel. Use explicit UTC offsets. Invalid input returns 400. Unpublished scheduling, past dates and changes after dispatch return 409. The last successful update under the campaign lock wins.

Both methods return 200 with nullable notify_at and announced_at timestamps, current eligible count and deliveries grouped by kind, state and total. Refresh after changes. Counts reflect retained records. A completed dispatch can have zero recipients. Only current opted-in version 2 registrations made by the cutoff can qualify. Unpublishing clears an unclaimed schedule. Once expanded, each delivery checks current publication again. An already accepted message cannot be recalled.

The email link opens `/unsubscribe#<signature-bearing-token>`. A deliberate click sends anonymous JSON `{"token":"…"}` to POST `/api/public/unsubscribe/`. A bad signature returns 400. A valid capability returns 204 even on repeat or after deletion. It only suppresses launch email for that registration. Avoid recording tokens in analytics. After deletion a fresh signup requires fresh consent. No suppression list of deleted addresses survives.

## Recovery

Run one Beat and at least one worker. Inspect `docker compose --profile jobs ps` and aggregate counts. Beat publishes an empty-argument sweep every ten seconds and a daily purge. Pending work survives broker downtime. Restore the broker and workers, check that due rows drain and run `python apps/api/manage.py purge_leads` for missed retention runs. The separate cache must be available for throttled routes.

A sweep expands up to ten campaigns and claims up to fifty messages. Connection failures and explicit transient SMTP refusals retry after 30, 60 and 120 seconds. Failed means permanent refusal, no submission or exhausted attempts. Sent means SMTP acceptance only. Skipped means an eligibility check failed. Unknown means an uncertain handoff or a sending claim older than five minutes. Never bulk requeue unknown rows. Reconcile with restricted provider evidence. Only after confirming nonacceptance and correcting the cause should an operator reset an individual failed row to pending with attempts zero and due now. Reset requests expire and their records are purged after one day at the next sweep of the daily purge. Prefer a fresh reset request.
