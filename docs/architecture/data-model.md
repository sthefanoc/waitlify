# Identity and proposed relationships

User, Campaign, CampaignDomain, ManagedName, Question, Lead, Delivery, Answer, Connection, Price, Payment, Event, Subscription and billing Receipt are implemented. Django supplies session, group and permission tables. The other entities below describe future ownership and cardinality, subject to review before migration.

```mermaid
erDiagram
  USER {
    uuid id PK
    string email UK "canonical: trimmed, lowercase, non-blank"
    string password "salted hash"
    string first_name
    string last_name
    boolean is_active
    boolean is_staff
    boolean is_superuser
    datetime last_login
    datetime date_joined
  }
  CAMPAIGN ||--o{ CAMPAIGN_DOMAIN : publishes
  CAMPAIGN_DOMAIN {
    uuid id PK
    uuid campaign_id FK
    string hostname
    string kind
    uuid proof
    boolean verified
    datetime expires
    datetime check_at "indexed verification schedule"
    string error
  }
  MANAGED_NAME {
    string hostname PK
  }
  CAMPAIGN {
    uuid id PK
    uuid owner_id FK
    string name
    string slug UK
    text description
    string status
    string brand
    string headline
    text supporting_text
    string cta
    string theme
    boolean centered
    boolean show_countdown
    int capacity "nullable positive"
    uuid public_key "nullable, active pages only"
    datetime notify_at
    datetime announced_at
    date launch_date "nullable"
    datetime created_at
    datetime updated_at
  }
  QUESTION {
    uuid id PK
    uuid campaign_id FK
    smallint position "unique within campaign"
    string kind
    string label
    string description
    boolean required
    jsonb options
    smallint max_length "nullable"
  }
  CONNECTION {
    bigint id PK
    uuid owner_id FK, UK
    string account UK
    boolean ready
    datetime checked
  }
  PRICE {
    bigint id PK
    uuid campaign_id FK, UK
    int amount
    string currency
  }
  PAYMENT {
    uuid id PK
    uuid lead_id FK "nullable"
    uuid campaign_ref
    string account
    string digest UK
    string session UK
    string intent UK
    string state
    int amount
    string currency
    string return_path
    datetime created
    datetime due "backlog monitor"
    int revision
  }
  EVENT {
    string id PK
    datetime received
  }
  USER ||--o| CONNECTION : links
  CAMPAIGN ||--o| PRICE : offers
  LEAD {
    string reservation
    datetime paid_at
    uuid id PK
    uuid campaign_id FK
    string name
    string email "unique within campaign"
    datetime consented_at "expiry and campaign timeline indexes"
    smallint consent_version
    boolean launch_opt_in
    datetime unsubscribed_at
  }
  LEAD o|--o{ DELIVERY : receives
  USER o|--o{ DELIVERY : resets
  DELIVERY {
    uuid id PK
    uuid lead_id FK "unique with kind"
    uuid user_id FK
    string kind "exactly one target"
    string state
    datetime due "backlog monitor"
    datetime created
    smallint attempts
    string fingerprint "reset only"
  }
  ANSWER {
    uuid id PK
    uuid lead_id FK
    uuid question_id "historical identifier"
    jsonb definition
    jsonb value
  }
  SESSION {
    string session_key PK
    text session_data "user id and password hash fingerprint"
    datetime expire_date
  }
  USER ||--o{ SESSION : "authenticates (no foreign key)"
  USER ||--o{ CAMPAIGN : owns
  USER ||--o| SUBSCRIPTION : holds
  SUBSCRIPTION {
    uuid owner_id PK,FK
    string customer UK
    string subscription UK
    string status
    datetime ends
    datetime grace
    boolean cancel
    uuid attempt
    string session
  }
  BILLING_RECEIPT {
    string event PK
    datetime received
  }
  CAMPAIGN ||--o{ QUESTION : defines
  CAMPAIGN ||--o{ LEAD : collects
  LEAD ||--o{ ANSWER : gives
  LEAD o|--o{ PAYMENT : attempts
```

## User identity

Milestone 02 removed `username`. The email address is the login identifier (`USERNAME_FIELD = "email"`). The primary key remains a non-sequential UUID.

Canonical form means the whole address is trimmed and lowercased by `canonicalize_email` in [managers.py](../../apps/api/modules/accounts/managers.py). `User.save()` and `UserManager.get_by_natural_key()` apply it, so login is case-insensitive while storage stays canonical. The database enforces the rule independently.

| Constraint | Rule | Status |
| --- | --- | --- |
| `email` unique | One account per canonical address | In migration 0003 |
| `accounts_user_email_not_blank` | `email <> ''` | In migration 0003 |
| `accounts_user_email_lowercase` | `email = LOWER(TRIM(email))` | In migration 0003 |

SQL `TRIM` strips spaces only, while `canonicalize_email` strips all surrounding whitespace, so the application rule is the stricter of the two. Rows written through `User.save()` always satisfy the constraint.

The migration path runs in two steps. `0002_canonicalize_user_emails` makes `username` nullable and canonicalizes every row, falling back to `username` when `email` is blank. It aborts before writing if any row lacks a valid address or two rows collide, and reports user UUIDs only. `0003_email_identity` drops `username`, makes `email` unique and adds the check constraints. Both migrations are reversible while every email fits in 150 characters.

## Sessions

`django_session` rows hold an encoded dictionary with the user id, the authentication backend and a fingerprint of the password hash. There is no foreign key. Changing a password changes the fingerprint, so every session created with the old password stops authenticating. A password change keeps the caller's own session by refreshing its fingerprint; a password reset keeps none. Expired rows remain until `python manage.py clearsessions` runs, which needs scheduling before production.

Password reset tokens are not stored. Django derives them from the user id, password hash, last login and a timestamp, so they expire after `PASSWORD_RESET_TIMEOUT` and stop validating once the password changes.

## Campaign ownership

[Migration 0001](../../apps/api/modules/campaigns/migrations/0001_initial.py) adds a required foreign key to the configured user. Django cascades account deletion to campaigns. The owner, descending creation time and descending UUID form a composite index for the list. A unique index reserves each slug globally. Check constraints require a nonblank name, a canonical slug and a known status. The [write API](../api/campaigns.md) enforces transitions between statuses. Direct SQL does not enforce the transition graph.

[Migration 0002](../../apps/api/modules/campaigns/migrations/0002_public_pages.py) embeds one page per campaign. PostgreSQL checks the palette, required copy and active status for non-null publication keys. The globally indexed slug narrows a public lookup to at most one row. The independent random key identifies the current publication. See [ADR 0004](../decisions/0004-public-pages.md).

## Questions

[Migration 0001](../../apps/api/modules/questionnaires/migrations/0001_initial.py) adds cascading questions. Positions range from 0 to 24 with deferred uniqueness per campaign. SQL checks the kind, text limits, incompatible options and nonempty label. The API enforces dense order, trimmed strings and unique choice labels. Revision hashes are derived on read. See [ADR 0005](../decisions/0005-questionnaires.md).

## Registration

Campaign migration 0003 adds capacity. Leads migration 0001 indexes consent time for expiry and enforces canonical email, unique campaign/email and unique lead/question pairs. Answer ownership follows its lead. The service copies definitions from that campaign under lock. PostgreSQL checks snapshot identity against the historical UUID. There is no live question foreign key. Deleting a question leaves history intact, while Django cascades lead deletion to its answers. See [ADR 0006](../decisions/0006-registration.md).

## Reservations and retention

Leads 0004 backfills free reservations. Payments 0001 constrains price and attempt minor units independently. The campaign reference is a snapshot. Lead removal sets the financial link to null. A retry after expiry creates a new lead and attempt. Event IDs are independent deduplication records. See [ADR 0009](../decisions/0009-stripe-connect.md). Creator subscriptions belong to a separate billing flow. Revisit owner relationships before adding workspace membership. Every relationship to User must use `settings.AUTH_USER_MODEL`.

Leads migration 0002 adds a B-tree on (campaign_id, consented_at, id) for bounded ranges and reversible time ordering with unique ties. The separate consent index still serves purges across campaigns. Answer lookup uses the existing unique (lead_id, question_id) index. Summaries derive from retained rows, with no aggregate table or new deletion dependency.

Billing 0001 creates an optional owner snapshot and independent deduplication receipts. Null provider IDs allow many Free owners. The snapshot and version-controlled limits determine effective entitlements at read time. User deletion cascades locally. Cancel hosted subscriptions separately before deleting an owner. Event identifiers expire after 30 days.

## Campaign domains

Campaign migration 0005 enforces one row per kind per campaign and one verified mapping per lowercase hostname. Ownership follows Campaign. Deletion cascades to mappings. ManagedName stores issued labels independently so deletion cannot redirect old links to a different owner. Custom verification uses an expiring UUID challenge. See [ADR 0011](../decisions/0011-domains.md).

The operational checks aggregate existing due times across tenants from a private management command. No new tracking table or migration is required. Certificate authorization reads the verified mapping, campaign publication and current subscription entitlement. Certificate material stays in Caddy storage.
