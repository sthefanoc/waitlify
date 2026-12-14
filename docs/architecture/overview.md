# Waitlify boundaries

```mermaid
flowchart LR
  Browser[React browser client] -->|same origin /api/| Vite[Vite dev proxy]
  Vite -->|HTTP loopback 8001| Django[Django REST Framework]
  Django -->|ORM via psycopg| DB[(PostgreSQL 17)]
  Django -->|OpenAPI| Schema[API consumers]
```

A modular monolith keeps database transactions within one process boundary. The browser has no database credentials. Vite serves local assets and forwards API requests. Production will need an equivalent routing boundary and hardened settings. The health request measures HTTP liveness only. Migrations and database tests check persistence separately.

Accounts owns identity. Future campaign operations must filter by authorized owner before object lookup and derive ownership on writes. Public endpoints will expose explicitly published fields only. UUIDs are identifiers. Permissions must be checked separately. Avoid collecting lead data until consent, retention and deletion rules exist.

See the [data model](data-model.md) and [first decision](../decisions/0001-foundation.md).
