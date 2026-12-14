# 0003 — Scope campaigns to the signed-in owner

Accepted for Milestone 03 on 2026-12-14.

## Context

One person manages each campaign today. List metadata can reveal private projects even when an object permission blocks detail requests. A future public URL may need a single namespace.

## Decision

Use one shared PostgreSQL table with a required foreign key to `settings.AUTH_USER_MODEL`. Derive ownership from the session on creation and call `for_owner` before filtering, counting or fetching a record. Treat another account’s UUID as missing. No API accepts ownership or trusted timestamps. This policy is enforced in application queries. PostgreSQL row-level security is not configured.

Reserve canonical slugs globally, including drafts. A conflict reveals availability only. Avoid sensitive information in slugs. Keep status transitions explicit, lock the owner-filtered row during writes, and keep launch dates informational. Archive is reversible. Permanent deletion releases the slug. Django cascades user deletion to owned campaigns.

## Alternatives

Object permissions alone cannot protect aggregate counts. Separate databases would complicate migrations and global uniqueness. Database row-level security could provide defense in depth but requires reliable tenant context on every connection and background task. Per-owner slugs would prevent global availability probing but require an additional namespace in future links.

## Consequences

New query paths must reuse the scope and include two-owner tests. Workspace support would require a data migration and a membership-aware access policy in place of the owner predicate. Revisit slug reuse before public links exist, and reconsider cascading deletion before collecting leads or retaining payment records. Concurrent edits to the same fields use the last successful write.
