# Identity and proposed relationships

Only User exists in application code today. Django supplies group and permission tables. The other entities below describe future ownership and cardinality, subject to review before migration.

```mermaid
erDiagram
  USER {
    uuid id PK
    string username UK
  }
  USER ||--o{ CAMPAIGN : owns
  USER ||--o{ SUBSCRIPTION : holds
  CAMPAIGN ||--o{ QUESTION : defines
  CAMPAIGN ||--o{ LEAD : collects
  LEAD ||--o{ ANSWER : gives
  QUESTION ||--o{ ANSWER : receives
  LEAD ||--o{ PAYMENT : attempts
```

Future constraints include unique active normalized email per campaign and matching campaigns on both sides of each answer. Serialize capacity decisions in a transaction. Keep payment attempts with currency and integer minor units separate from signup state. Confirm payment via verified, deduplicated provider events and reconcile out-of-order delivery. Creator subscriptions belong to a separate billing flow. Revisit owner relationships before adding workspace membership.
