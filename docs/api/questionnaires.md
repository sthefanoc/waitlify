# Campaign questionnaire

GET and PUT `/api/campaigns/{campaign_uuid}/questionnaire/` require an authenticated session. Send JSON and a fresh X-CSRFToken from GET `/api/auth/csrf/` on PUT. Both return 200 with the ordered document and no-store headers. Start with GET and copy its opaque revision into the replacement.

```json
{
  "revision": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "questions": [
    {"kind":"short_text","label":"Your role","max_length":60},
    {"kind":"single_choice","label":"Preferred time","options":["Morning","Afternoon"],"required":true}
  ]
}
```

The example revision is illustrative. Every returned question includes a UUID `id`. Retain it to update or move a question. Omit it to create. A kind change with an existing ID returns a new UUID. Omitted rows are deleted. An empty array clears the questionnaire. Array order sets positions. A maximum of 25 rows applies in every campaign status.

| Field | Rule |
| --- | --- |
| label | Required plain text, 1–120 characters |
| description | Plain text through 500 characters, defaults to empty |
| required | JSON boolean, defaults to false |
| kind | short_text, long_text, single_choice, multiple_choice or boolean |
| max_length | Positive integer for text. Missing or null selects the maximum of 200 short or 2,000 long. Otherwise omit or use null for non-text. |
| options | Ordered array of 2–12 distinct strings for either choice kind, 1–80 characters each. Other kinds accept only the default empty array. Boolean shows Yes and No. |

Strings are trimmed. Angle brackets, unknown properties and duplicate case-folded options are rejected. A 400 indicates invalid JSON, invalid configuration or repeated or unknown question IDs. A 403 indicates missing authentication or failed CSRF. A 404 hides missing and foreign campaigns. A 409 means the saved content changed. Preserve local work before fetching the current document and reconciling. Other methods for mutation return 405. Non-JSON writes return 415.

The [public read](campaigns.md) includes an ordered `questions` array containing id, kind, label, description, required, options and max_length, alongside the document revision. No separate publication switch exists. Use the [registration endpoint](registrations.md) for answers. The generated OpenAPI contract is available at `/api/schema/`.
