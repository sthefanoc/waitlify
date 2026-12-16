# Operations contract

Anonymous GET /api/health/ reports process liveness. GET /api/ready/ returns HTTP 200 with `{"status":"ok"}` after a database query and both Redis pings. A dependency error returns HTTP 503 with `{"status":"unavailable"}`. Neither endpoint checks SMTP, Stripe or worker progress. Use the dashboard origin. Alias hosts reject both paths.

GET /internal/certificate/?domain=... is a private proxy callback on api:8000. A 204 allows the exact application host or a currently routable mapping. A 403 denies issuance. Caddy blocks external access. This middleware callback sits outside DRF. Generate the public OpenAPI contract with the README command.

POST /api/campaigns/{id}/domains/ now returns 429 after ten managed claim attempts per authenticated user per hour. Reads, removal and DNS retry stay available. Cache-based throttling is approximate and resets on cache loss.
