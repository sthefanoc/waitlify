# Campaign API

Management paths require a Django session. For each write, call `GET /api/auth/csrf/`, retain the cookies and send the returned `csrf_token` as `X-CSRFToken`. Use JSON bodies. See [authentication](authentication.md) and the generated contract at `/api/schema/`.

| Method and path | Success | Behavior |
| --- | --- | --- |
| GET /api/campaigns/ | 200 | Owner’s campaigns, newest first, UUID descending for ties |
| POST /api/campaigns/ | 201 | New draft |
| GET /api/campaigns/{id}/ | 200 | One campaign by UUID |
| PATCH /api/campaigns/{id}/ | 200 | Partial edit, returns updated campaign |
| DELETE /api/campaigns/{id}/ | 204 | Permanent deletion with no response body |

The list returns `count`, `next`, `previous` and `results`. Pagination links are nullable. Use `?page=1&search=orbit&status=draft` for a 20-item page with case-insensitive name or slug substring search and an exact status. All filters and counts operate within the session owner’s rows.

## Create and edit

```json
{"name":"Orbit","slug":"Orbit Preview","description":"Early access","launch_date":"2030-03-12"}
```

Name (1–120 characters after trimming) and slug (1–80 characters) are required on creation. Replace underscores with hyphens, apply Django ASCII slugification and reject empty results. The example stores `orbit-preview`. All accounts share the namespace. Changing the name alone leaves the slug intact. Description defaults to an empty string and accepts up to 3,000 characters. The optional date accepts YYYY-MM-DD or null. It does not schedule a transition.

Create with status omitted or `draft`. A response includes the campaign and page fields plus read-only UUID `id`, ISO timestamps `created_at` and `updated_at`, and `transitions`, an array of available target statuses. For example, PATCH with `{"status":"active"}`. Sending the current status is allowed.

| Current | Allowed targets |
| --- | --- |
| draft | active, archived |
| active | paused, archived |
| paused | active, archived |
| archived | draft |

All statuses start private. Publication requires an explicit request. Confirmation happens in the dashboard. API deletion is immediate and releases the slug.

## Errors

- 400 for invalid fields, unknown keys (including owner), invalid transitions or status filters. A slug conflict returns `{"slug":["This slug is unavailable."]}`.
- 403 for missing authentication or failed CSRF validation.
- 404 for a missing UUID, another owner’s campaign or an invalid page.
- 405 for unsupported methods such as PUT. Use PATCH for edits.
- 415 for unsupported request body formats.

## Page settings

POST and PATCH accept these optional page fields. Text is trimmed, rejects angle brackets and must be nonblank except supporting text. Only JSON booleans are accepted for flags. Unknown keys are rejected.

| Field | Limit or choices | Default |
| --- | --- | --- |
| brand | 60 | Coming soon |
| headline | 140 | Something new is on the way |
| supporting_text | 1000 | empty |
| cta | 40, clipboard label | Share this page |
| theme | indigo, forest, sunset | indigo |
| centered | boolean | true |
| show_countdown | boolean | false |

PATCH an active campaign with `{"headline":"Orbit opens soon","publish":true}` to save and publish atomically. Activation and publication can share a PATCH. Publishing a non-active target returns 400. Omit write-only `publish` to retain visibility during normal edits. Send false to revoke. Read-only `public_path` is null or `/p/{slug}/{public_key}`. Leaving active revokes publication. Changing the canonical slug while live rotates the random UUID. Republish explicitly after reactivation. Saved changes to visible fields are live immediately.

## Anonymous read

GET `/api/public/campaigns/{slug}/{public_key}/` using the path segments above. No session or CSRF required. A matching active publication returns 200 with no-store and exactly the seven page fields plus `revision`, ordered [questions](questionnaires.md) and `launch_date` (null unless set and enabled). The date denotes 00:00 UTC. The timer stops counting at zero and never changes status. Missing, revoked and mismatched links return 404. Writes return 405. Neither the public UUID nor slug grants management access.

Owner POST and PATCH accept nullable integer `capacity` (1–2147483647). Null is unlimited. Reducing capacity retains existing leads and blocks new entries while occupancy meets or exceeds the limit. The public page omits capacity and counts. See [registration](registrations.md).
