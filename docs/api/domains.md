# Campaign domains

Use the dashboard origin, session cookie and fresh CSRF header for writes. GET and POST `/api/campaigns/{campaign_uuid}/domains/` return `zone`, effective `plan`, plan `limits`, account `used` counts and campaign `items`. Each item contains id, kind, hostname, state, proof, expires and error. Billing usage and plans now include managed and custom counts.

| POST body | Effect |
| --- | --- |
| `{"action":"managed","hostname":"demo"}` | Immediately reserve the label in the configured zone |
| `{"action":"custom","hostname":"join.example.org"}` | Queue a one-day challenge after commit |
| `{"action":"retry","id":"<uuid>"}` | Request a check or rotate an expired challenge |
| `{"action":"remove","id":"<uuid>"}` | Delete the mapping immediately and release quota |

Expect 200 with the current snapshot. Refresh after asynchronous checks. Errors include 400 for invalid input, 403 for missing authentication or CSRF, 404 for inaccessible campaigns or records and 409 for conflicts or quota. Use one of each kind per campaign. Pending, suspended and expired rows count until removed. Labels use ASCII letters, digits and interior hyphens. The API folds case and removes a trailing dot. Punycode, wildcards, address literals, reserved labels and overlapping application names are unsupported. Choose a separate hostname with at least three labels.

For a custom name publish exactly one TXT at `_waitlify.join.example.org` containing the displayed UUID and a DNS-only CNAME at `join.example.org` pointing to `edge.<zone>.`. Leave both records in place. Pending checks retry after ten minutes. Verified leases last two hours with checks due every thirty minutes. Beat scans every five minutes. Missing or changed evidence ends verified access when observed. Resolver failures suspend routing pending retry. Expiry requires a fresh TXT. DNS propagation and resolver caches can delay detection. To transfer, remove the old mapping and TXT, create the new claim and publish its fresh proof. Without cooperation, replace the TXT and wait for the old verification to fail before retrying. Remove dangling DNS records when leaving.

Active means the mapping is eligible. Publication and TLS remain independent. GET / loads the public build with the canonical link. Only its assets, the current anonymous page GET and its registration POST are supported on aliases. See [registration](registrations.md). A paid campaign links to the canonical form before any payment token is created. Removal or downgrade leaves canonical links, receipts, lead data and payment history intact.
