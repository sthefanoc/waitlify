---
title: "Building a Django and React monorepo around a single health request"
description: "How Waitlify uses a small HTTP contract to exercise Django, React, PostgreSQL, Vite and CI before adding authentication."
date: "2026-12-14"
tags:
  - Django
  - React
  - Software Engineering
status: draft
---

# Building a Django and React monorepo around a single health request

## Introduction

An empty repository offers a short window in which changing a database identity costs almost nothing. Once campaign records, payments and permissions refer to that identity, the same decision can become a migration project. I wanted to use that window carefully without committing to a complete data model for a product that has yet to collect its first signup.

Waitlify will let creators publish waitlists and manage responses. Eventually a public visitor and an authenticated creator will interact with the same campaign through different APIs. For the first milestone I chose a much smaller question. Can someone clone the repository, create a database, start both development servers and see a React page respond to a real Django request?

## What We Are Building

The first page reports whether the browser can reach the API. The entire success payload fits on one line.

```json
{"status":"ok"}
```

That small response makes an effective debugging tool. If Django returns JSON directly but the same path on the frontend returns HTML, the first place to look is the development proxy. If both requests work and the page still reports a failure, inspect how the component interprets the response. Each observation narrows the search to a different part of the system.

The response also has a deliberately limited meaning. A process can answer a request while its database is unavailable. Running a migration against PostgreSQL provides separate evidence about the connection, the database role and the schema. A future deployment may need a readiness probe that checks dependencies before directing traffic to a replica.

## Architectural Decisions

I put the Django project in `apps/api` and the React application in `apps/web`. The applications have separate dependency graphs and build commands. Keeping them in one repository lets a reviewer inspect a change to a response alongside the component that consumes it. CI can still run Python and JavaScript checks independently.

For the server I chose the Django 5.2 LTS line and Django REST Framework. Django supplies the ORM, migrations, sessions and user model machinery. DRF provides a common place to declare permissions and describe HTTP responses. A modular monolith keeps a future campaign capacity check and the corresponding signup within one database transaction. Splitting those operations across services would introduce failure cases before there is any evidence that we need the separation.

PostgreSQL runs inside Compose. Python and Node run on the host. This arrangement gives me native reload behavior and a persistent database without requiring every contributor to install a database server. The cost is a pair of host runtimes to document and maintain. The [decision record](https://github.com/sthefanoc/waitlify/blob/staging/docs/decisions/0001-foundation.md) captures that trade-off.

## Implementation

The first persistence decision lives in the [accounts model](https://github.com/sthefanoc/waitlify/blob/staging/apps/api/modules/accounts/models.py). Extending AbstractUser retains Django’s existing username and password behavior while allowing a UUID primary key. Setting AUTH_USER_MODEL before generating the initial migration determines which table Django’s swappable user dependencies resolve to.

This matters even with no campaign table. A future campaign can refer to settings.AUTH_USER_MODEL and follow the installed identity model. A UUID alone says nothing about whether a caller can read a campaign. The eventual query must also restrict the available records to those the authenticated principal may access. I documented that distinction in the [architecture overview](https://github.com/sthefanoc/waitlify/blob/staging/docs/architecture/overview.md).

The [Compose service](https://github.com/sthefanoc/waitlify/blob/staging/docker-compose.yml) contains two details that affect the development loop.

```yaml
ports:
  - "127.0.0.1:55432:5432"
volumes:
  - pgdata:/var/lib/postgresql/data
healthcheck:
  test: ["CMD", "pg_isready", "-U", "waitlify", "-d", "waitlify"]
  interval: 2s
  timeout: 3s
  retries: 30
```

The port mapping keeps the listener on the host’s loopback interface. Inside the container PostgreSQL still listens on its usual port. The health check runs there too, so it needs no knowledge of the host port. Compose can wait for the check before the developer runs migrations. A successful readiness signal still leaves one important question open. Can Django connect from the host using the credentials in its environment?

The browser also sees a different address from the one used behind the scenes. A relative request to `/api/health/` reaches Vite, whose proxy forwards it to Django. The browser can use the same path when a deployment routes API traffic through a reverse proxy. This keeps a development hostname out of the compiled client. When login arrives, I will need to check cookie behavior and CSRF origin validation on actual unsafe requests. A GET cannot exercise those rules.

## Challenges and Solutions

Two common ports were already occupied on the development machine. Other containers published both 5432 and 8000. Stopping them would have made this checkout depend on the state of unrelated projects. Instead I mapped PostgreSQL to 55432 and chose 8001 for Django. The environment template, proxy and README need to agree on those choices. Testing through the proxy catches a stale API target that an isolated component test would miss.

A second problem appeared before Django could start. The package file host repeatedly closed the TLS connection during installation. The PyPI metadata service remained reachable. I downloaded binary wheels from a mirror and compared each filename and SHA-256 digest with the corresponding release metadata from PyPI. All 24 matched before installation. I kept that workaround local so contributors can use the standard package index. Version pins make dependency changes visible in review, though they do not provide the same integrity guarantee as a lock file with hashes.

## Testing and Validation

I started with a database check that bypasses Django entirely.

```sh
docker compose up -d --wait
docker compose exec -T db psql -U waitlify -c 'select current_database()'
```

The query returned `waitlify`. That established a baseline for diagnosing any subsequent migration failure. It also illustrated why a single green status indicator can be misleading. The command uses a connection inside the container and never crosses the published host port.

Django applied the initial accounts migration and the framework migrations against the host connection. All 11 backend tests passed, including UUID persistence, anonymous access to health and denial on a view that inherits the default policy. Ruff, Django system checks, migration drift detection and OpenAPI validation passed.

The [client](https://github.com/sthefanoc/waitlify/blob/staging/apps/web/src/lib/health.ts) treats the response as untrusted input. TypeScript cannot prove that a remote process returned the expected object. The runtime guard reads

```ts
export function isHealthyPayload(body: unknown): boolean {
  return typeof body === 'object' && body !== null && 'status' in body && body.status === 'ok';
}
```

All 12 frontend tests passed. The component tests substitute fetch so that failures and retries are deterministic. I also sent HTTP requests to Django on 8001 and Vite on 5173. Both returned 200 with the expected JSON. That live check covers the proxy configuration, while browser rendering and keyboard behavior still deserve a manual review.

## Lessons Learned

A useful foundation gives each failure a location. The container health check, the migration, the public API request and the component test exercise different boundaries. Combining them into a single indicator would obscure which assumption broke. Keeping those checks separate also makes it possible to run most frontend work without a database.

## Next Steps

Milestone 02 will use the custom user model for registration and session management. The next integration test should follow a browser through obtaining a CSRF token, submitting credentials, reading the current user and signing out. A second request without a valid token should fail. Those tests will give the authentication boundary the same kind of observable evidence that the health request provides today.
