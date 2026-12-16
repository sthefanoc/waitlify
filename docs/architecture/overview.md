# Waitlify boundaries

```mermaid
flowchart LR
  Browser[React browser client] -->|same origin /api/ with session and CSRF cookies| Vite[Vite dev proxy]
  Vite -->|HTTP loopback 8001| Django[Django REST Framework]
  subgraph Django modules
    Campaigns[modules.campaigns]
    Health[modules.health]
    Accounts[modules.accounts<br/>views, serializers, services, throttles]
  end
  Visitor[Public React route] -->|GET without credentials| Vite
  Django -->|slug and publication key| Public[PublicPage]
  Public -->|active rows only| DB
  Django -->|session owner| Reports[modules.leads.dashboard]
  Reports -->|authorized campaign| Read[modules.leads.reporting]
  Read -->|filtered rows and grouped snapshots| DB
  Django -->|owner GET and PUT| Questions[modules.questionnaires]
  Questions -->|lock campaign on save| DB
  Public -->|publication checked again| Visible[PublicQuestion]
  Visible --> DB
  Django --> Health
  Django -->|session and CSRF| Campaigns
  Campaigns -->|owner scoped ORM| DB
  Django --> Accounts
  Accounts -->|ORM via psycopg| DB[(PostgreSQL 17<br/>users, sessions and campaigns)]
  Accounts -->|shared Redis| Throttle[(Throttle counters)]
  Accounts -->|welcome or existing account| Mail[Local Mailpit]
  Django -->|registration and delivery intent| DB
  Beat[Celery Beat] -->|periodic jobs| Broker[Redis broker]
  Broker --> Worker[Celery worker]
  Worker <-->|claim, recheck, record outcome and purge| DB
  Worker -->|SMTP| Mail
  Django -->|OpenAPI| Schema[API consumers]
```

A modular monolith keeps database transactions within one process boundary. The browser has no database credentials. Vite serves local assets and forwards API requests, so the browser sees one origin and session cookies need no cross-site configuration. Production will need an equivalent routing boundary and hardened settings. The health request measures HTTP liveness only. Migrations and database tests check persistence separately.

## Accounts module

Accounts owns identity and authentication. The module follows a transport and domain split.

- `views.py` declares HTTP behavior, permissions, throttles and OpenAPI annotations. Every view inherits `CsrfEnforcedAPIView`, which runs Django's CSRF check for anonymous and authenticated callers alike.
- `serializers.py` validates input and calls Django's `authenticate` and password validators.
- `services.py` holds business rules: registration, reset link construction, reset token resolution and password persistence. It never logs email addresses, passwords or tokens.
- `throttles.py` adds a rate limit keyed on a SHA-256 digest of the submitted email.
- `managers.py` defines `canonicalize_email` and the email-based `UserManager`.

Sessions are stored in PostgreSQL by `django.contrib.sessions`. The session cookie is `HttpOnly` and `SameSite=Lax`, and is marked `Secure` whenever `DJANGO_SECURE_COOKIES` is true. Welcome and duplicate account notices run synchronously inside the request. Their failures are logged with the user UUID and exception class and never change the response.

## Sign-in sequence

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as Django /api/auth/
  participant D as PostgreSQL
  B->>A: GET csrf/
  A-->>B: 200 {csrf_token} + csrftoken cookie
  B->>A: POST login/ X-CSRFToken, {email, password}
  A->>A: CSRF check, then throttles (IP, email digest)
  A->>D: look up canonical email, verify hash
  A->>D: create session, rotate key
  A-->>B: 200 user + new sessionid cookie, CSRF token rotated
  B->>A: GET me/
  A-->>B: 200 user
  B->>A: GET csrf/ then POST logout/ X-CSRFToken
  A->>D: delete session
  A-->>B: 204
```

The client fetches a fresh CSRF token before every unsafe request because login rotates it.

## Password reset sequence

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as Django /api/auth/
  participant M as Email backend
  B->>A: POST password/reset/ {email}
  A->>A: find active user with usable password
  A->>A: enqueue reset in PostgreSQL if eligible
  A-->>B: 202 generic acknowledgement (same for unknown email)
  participant W as Worker
  W->>M: recheck committed request and send frontend link
  B->>B: open /reset-password/:uid/:token
  B->>A: POST password/reset/confirm/ {uid, token, new_password}
  A->>A: lock user row, check token, validate and save password
  A-->>B: 204, all sessions for the account invalidated
```

Reset links are built from the `DJANGO_FRONTEND_URL` setting, never from the request `Host` header. Token validation and the password update run in one transaction that holds a row lock on the user, so a concurrent submission of the same link waits, then sees the new password hash and fails.

## Ownership and future modules

Campaigns uses DRF session authentication and the default authenticated permission. The protected React routes call the same HTTP client as account settings. The client obtains a fresh CSRF token before POST, PUT, PATCH and DELETE.

The [campaign module](../../apps/api/modules/campaigns/) filters by the signed-in account before search, counts, pagination and UUID lookup. Creation supplies the owner on the server. PATCH and DELETE hold a row lock through validation and persistence. Lifecycle rules live in the model module and the response includes available transitions. PostgreSQL enforces slug uniqueness across all owners. See [ADR 0003](../decisions/0003-campaign-ownership.md) for the privacy implications.

The public route sits outside RootLayout. Its anonymous read uses a dedicated serializer and never-cache headers. The dashboard and visitor share a renderer. Only opted-in dates leave the server. See [ADR 0004](../decisions/0004-public-pages.md). UUIDs are identifiers. Permissions must be checked separately.

The [builder](../../apps/web/src/features/campaigns/Builder.tsx) keeps drafts in component state. One ordered replacement carries the previous revision. The [service](../../apps/api/modules/questionnaires/services.py) reconciles IDs under a campaign lock. Owner previews remain disabled. Published forms submit against that same revision. See [ADR 0005](../decisions/0005-questionnaires.md).

Before production, `DJANGO_NUM_PROXIES` must match the deployed proxy chain.

See the [data model](data-model.md), the [authentication API reference](../api/authentication.md) and decisions [0001](../decisions/0001-foundation.md) and [0002](../decisions/0002-session-authentication.md).

## Anonymous registration

```mermaid
sequenceDiagram
  participant Visitor
  participant API
  participant PostgreSQL
  Visitor->>API: GET published page
  API-->>Visitor: Design, ordered questions and revision
  Visitor->>API: POST consent, identity, revision and answers
  API->>PostgreSQL: Begin and lock matching active publication
  API->>PostgreSQL: Read current definitions
  API->>API: Check revision and answers
  API->>PostgreSQL: Check capacity and resolve campaign email
  opt First submission with space
    API->>PostgreSQL: Insert lead and answer snapshots
  end
  API->>PostgreSQL: Commit
  API-->>Visitor: Generic receipt
```

This is the successful path. A changed document or exhausted capacity ends the request before insertion. The session-free endpoint has no read operation. Owner changes still require session authentication and CSRF. See [failure responses](../api/registrations.md).

## Owner reporting

The campaign panel requests analytics and the first page independently on expansion. A page contains identity and time only. Opening a row requests history. Closing the panel unmounts the views and cancels outstanding reads. The CSV action posts applied filters with CSRF and downloads a private attachment. Use synchronous WSGI for streaming and disable proxy buffering on this path. No background jobs, additional data stores or tracking calls are involved.

See [ADR 0007](../decisions/0007-lead-reporting.md) and the [owner endpoints](../api/leads.md).

## Paid reservation boundary

The free registration sequence above remains the default. The [payment service](../../apps/api/modules/payments/) uses PostgreSQL for both recovery scheduling and deduplication. Redis carries periodic work. See [ADR 0009](../decisions/0009-stripe-connect.md).

```mermaid
sequenceDiagram
  participant V as Visitor
  participant A as Django
  participant D as PostgreSQL
  participant S as Stripe Connect
  participant W as Celery
  V->>A: Registration, displayed quote and random token
  A->>D: Lock campaign, commit pending lead, answers and attempt
  A->>S: Account scoped Checkout with stable request key
  A->>D: Save session reference
  A-->>V: Hosted URL or pending
  V->>S: Hosted card checkout
  S-->>V: Return to public page
  S->>A: Signed connected account event
  A->>D: Deduplicate and move reconciliation forward
  W->>D: Lease due attempt
  W->>S: Retrieve session, intent and charge
  W->>D: Check revision and atomically apply result plus eligible receipt
  V->>A: Query by private token
  A-->>V: Current reservation state
```

The browser can also request reconciliation when resuming. No card entry or webhook body goes through Redis. Reports aggregate free and verified paid rows by consent day. The owner list includes held and suspended rows, so list totals can exceed analytics. A launch additionally requires payment by the scheduled cutoff.

## Creator subscriptions

~~~mermaid
flowchart LR
  Dashboard -->|session and CSRF| Billing
  Billing -->|platform customer| Stripe[Stripe Billing]
  Stripe -->|signed event| Hook
  Hook --> Redis
  Beat --> Redis
  Redis --> Worker
  Worker -->|read current subscriptions| Stripe
  Worker --> Snapshot[(Subscription)]
  Activation --> Policy
  Registration --> Policy
  Policy --> Snapshot
  Policy --> Usage[(Campaigns and leads)]
  Registration -->|admitted paid attempt| Connect
~~~

Billing never uses connected account headers or writes reservation outcomes. A signed notice queues a fresh read. Every fifteen minutes the scanner schedules each mapped owner independently. The subscription lock serializes provider reads with changes to local grants. Quota writes lock the affected campaign, then the owner, then any subscription. Dashboard counts are advisory. See [ADR 0010](../decisions/0010-billing.md).

## Campaign host boundary

```mermaid
flowchart LR
  Owner --> Dashboard --> Session[Session and CSRF] --> Claims[Owner domain API]
  Claims --> DB[(PostgreSQL)]
  Claims --> Queue[Redis]
  Beat --> Queue --> Worker[Celery DNS checks]
  Worker --> Resolver[Recursive DNS]
  Worker --> DB
  Visitor --> Alias[Validated alias]
  Alias --> DB
  Alias --> Shell[Public React build]
  Shell --> Public[Campaign-bound public endpoints]
  Public --> DB
  Shell -->|paid signup| Canonical[Canonical publication]
  Canonical --> Checkout[Existing Connect flow]
```

Alias middleware checks the exact host and current publication before dispatch. It isolates anonymous API requests in a two-route URL configuration, clears cookies and substitutes an allowed internal host only after matching method and path. Registration rechecks the domain under lock. Email links and Checkout return paths continue using the configured first-party origin. See [ADR 0011](../decisions/0011-domains.md).

## Release boundary

```mermaid
flowchart LR
  Browser -->|HTTPS| Caddy
  Caddy -->|private certificate query| Django
  Caddy -->|original host| Django
  Django --> React[Built assets]
  Django --> DB[(PostgreSQL)]
  Django --> Cache[(Throttle Redis)]
  Django --> Broker[(Queue Redis)]
  Beat --> Broker --> Worker
  Worker --> DB
  Worker --> SMTP
  Worker --> DNS
  Worker --> Stripe[Test Stripe]
  DB --> Backup[Encrypted off-host copy]
```

Only Caddy accepts public connections. Host-based authorization happens before session processing. [ADR 0012](../decisions/0012-release.md) describes costs and the change to certificate issuance.
