# 0006 · Registration integrity and retention

Accepted for Milestone 06.

## Context

A publication may change while a visitor types. Two visitors can claim the last place and a retry can carry different answers. Mutable choice labels make historical interpretation unsafe.

## Decision

Use the same campaign row lock as owner writes. Resolve publication inside the transaction, compare the ordered document revision, validate every answer and check capacity before looking up the normalized email. Store one active lead per campaign and address. Acknowledge valid duplicates identically and preserve the original. A full list returns the same conflict regardless of membership.

Copy only answered definitions, including ordered options and original position, from the locked campaign. Treat snapshots as append-only in application code. Each answer inherits its campaign through its lead. Never join to mutable questions to interpret history. Hard-delete records on verified removal, parent deletion or the scheduled 180-day purge. See [operating policy](../api/registrations.md).

## Alternatives and consequences

A uniqueness constraint alone cannot serialize capacity checks across addresses. Locking trades throughput on a popular campaign for a simple invariant. Counting uses the campaign index and grows with enrollment. Separate immutable definition tables would reduce repeated JSON at the cost of version management and cleanup. Snapshots duplicate text and omit unanswered prompts. Direct privileged writes bypass service validation. New write paths must use the same locking and ownership rules.

A public duplicate error would disclose membership. A generic receipt reduces disclosure but leaves timing differences and no proof of address control. Throttling mitigates accidental and low-volume abuse. Retention depends on a scheduled management command. Revisit before taking payments or adding other retention obligations.
