# 0007 — Reports from retained registrations

## Context

Consent permits organizer access for the waitlist. An unanswered prompt leaves no snapshot. Pages have no visitor counter. The same question UUID may span different option sets.

## Decision

Authorize the parent campaign before querying leads. Use POST bodies for filters and apply the same query to streamed CSV. Include one JSON history per row to preserve types and original option order. Never persist export files in the service.

Count retained leads by consent time in UTC. Hard deletion and the scheduled purge remove contributions on subsequent reads. Group answers by the full saved JSON definition, including UUID, position, label, description, options, required flag, kind and limit. A move splits versions. Returning to an identical definition combines observations. Display indices are local to the report. Count one answer per respondent in that group and each selected option once. False counts as an answer. Skipped prompts contribute nothing. Only count text submissions. Do not estimate exposure, completion or conversion.

## Alternatives

Live question joins would lose deleted prompts. Wide CSV headings collide across versions. Permanent counters complicate removal. GET search parameters can expose addresses in logs.

## Consequences

The database groups definitions and selection combinations. Work scales with campaign volume and version diversity. Substring search and JSON predicates may scan campaign data. Check representative query plans before adding trigram or JSON indexes. Offset pages can shift during writes and individual SQL statements can see different commits. Refresh when reconciling counts. The synchronous export holds a worker and cursor while streaming. The dashboard buffers a Blob, so use a streaming HTTP client with session and CSRF for very large exports.
