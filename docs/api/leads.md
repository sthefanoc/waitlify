# Owner lead reports

All routes below start at `/api/campaigns/{campaign_uuid}/leads/`. Use session cookies. POST JSON with a fresh X-CSRFToken from GET `/api/auth/csrf/`. Success returns 200 and no-store. Missing sessions or failed CSRF return 403. Unknown and foreign resources return 404 for authenticated callers. Invalid filters return 400. See generated examples of request and response types at `/api/docs/`.

| Method | Suffix | Result |
| --- | --- | --- |
| POST | search/ | Filtered total and rows with id, name, email and consented_at |
| GET | {lead_uuid}/ | One row and history, an ordered array of definition and value pairs |
| GET | analytics/ | Campaign total, capacity, utilization, days and questions |
| POST | export/ | Attachment leads.csv containing every matching row in search order |

## Request body

Start with `{}`. For example, send the following to search.

```json
{"search":"example.org","start":"2026-12-01","end":"2026-12-14","sort":"name","page":1,"size":20}
```

- Search matches case-insensitive substrings of name or email. Dates include both UTC days. End must precede 9999-12-31.
- Sort by `-consented_at` (default), `consented_at`, `name` or `email`. UUID breaks ties in the same direction. Database collation controls text ordering.
- Page starts at 1 and size defaults to 20 (1–100). Beyond the last page, rows is empty. Omit page and size on export.
- Copy one exact `questions[].definition` from analytics to `definition` to require an answer to that version. Optionally send `selection` as an exact choice label or the string `true` or `false`. Multi-select matches membership. Text supports presence only. All supplied conditions must match.

## Interpretation and handling

Days contain day and count for nonempty UTC days. Utilization is a fraction, can exceed one after a capacity reduction, and is null alongside unlimited capacity. Each summary contains definition, answered and counts by option or boolean string. See [grouping rules](../decisions/0007-lead-reporting.md).

The UTF-8 CSV starts with a BOM, quotes every field and uses CRLF. Columns are id, name, email, registered_utc and answers_json. Parse CSV first, then parse the final column as JSON. Empty history is []. Potential formula prefixes in names and addresses receive a leading apostrophe. Import columns as text. Treat extracted JSON strings as untrusted if transferring them into other spreadsheets. Large cells can exceed spreadsheet limits. Prefer a CSV parser for complete history.

Never log bodies, SQL parameters, downloads or raw paths containing identifiers. Configure proxies and error reporting to redact them. Follow the [consent and removal procedure](registrations.md) for all copies, including exports. Close the panel after use. Existing downloads and open browser views cannot be remotely revoked.
