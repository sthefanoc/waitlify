# 0005 — Save an ordered questionnaire as one document

Accepted for Milestone 05 on 2026-12-14.

## Context

A reorder can involve every question. Two tabs can edit a campaign before it has any questions. Published pages must respect [link revocation](0004-public-pages.md).

## Decision

Store UUID rows with a campaign foreign key. Keep bounded choice labels in JSON because they have no independent lifecycle yet. Save all rows through one owner-scoped PUT, locking the campaign before comparing a digest of the ordered owner representation. PostgreSQL checks unique positions at commit. Changing kind replaces the row. Public reads recheck the publication in the question query and expose an explicit field list.

## Alternatives

Independent writes would require coordination for partial failures and temporary ordering conflicts. A JSON document on Campaign would make relational references difficult. Separate option rows would support durable option identity at the cost of another reconciliation step.

## Consequences

The 25-row cap bounds work. A stale document requires reconciliation. Identical content has the same revision. Saving publishes immediately if a link is live. Deletion is permanent and cascades with the campaign. Before collecting responses, introduce immutable question and option versions or snapshots, protect referenced history from deletion and enforce campaign agreement for leads and answers. Never interpret historical choices by current array index or mutable label.
