# 0004 — Explicit publication and disposable links

Accepted for Milestone 04 on 2026-12-14.

## Context

Existing active campaigns contain private text. ADR 0003 permits slug reuse after deletion. An old bookmark could otherwise lead to an unrelated owner's page.

## Decision

Store bounded page fields on Campaign alongside a nullable random publication UUID. Require active status and explicit publication. Use the existing transaction and owner lock. Rotate the key on a live slug change and discard it on revocation. Match both segments on anonymous reads. Return allowlisted copy and presentation settings only. Use fixed high-contrast palette pairs and a fixed clipboard action. Interpret date-only launches as midnight UTC.

## Alternatives

Automatic publication would expose existing content without consent. A permanent slug registry would retain deleted names and restrict reuse. JSON would require separate shape validation. Independent page versions could support staged edits at the cost of synchronization and rollback rules.

## Consequences

The link is longer and must be redistributed after rotation. Anyone can share it. It is public information. No-store responses limit stale reads but cannot recall copies or already rendered content. Edits are live and concurrent writes to the same fields remain last-write-wins. Date precision excludes local launch hours. Custom styles, external destinations and visitor data collection stay outside this decision.
