# 0001 — One repository and one relational database

## Context

A single developer needs repeatable checks across a browser client and an API. Later signup flows require atomic updates and uniqueness under concurrency.

## Decision

Use a modular Django 5.2 LTS application with DRF and PostgreSQL 17, a UUID AbstractUser from migration one, and a separately built React client. Keep both in one repository. Run PostgreSQL in Compose and run development servers on the host for fast reloads.

## Alternatives

Separate services add coordination to schema changes. SQLite would leave PostgreSQL behavior unchecked. Django’s built-in user would make a later primary key change affect existing foreign keys. Full containerization would remove host toolchain dependencies at the cost of additional development images.

## Consequences

One PR can update schema, API and client together. Developers need Python and Node locally. UUID indexes cost more space than integer indexes. Session-based writes will require CSRF handling and origin checks. Revisit service separation only with evidence of an independent scaling or release need.
