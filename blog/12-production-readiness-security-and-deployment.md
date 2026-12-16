---
title: "Testing a multi-tenant Django release from TLS to the email outbox"
description: "How Waitlify exercises tenant isolation, hostname authorization, recovery and asynchronous delivery in a disposable release environment."
date: "2026-12-15"
tags:
  - Django
  - React
  - Software Engineering
  - Playwright
status: draft
---

# Testing a multi-tenant Django release from TLS to the email outbox

## Introduction

A visitor can open a branded campaign, submit a questionnaire and see a receipt while the service responsible for sending confirmation emails is offline. An owner can also remove a campaign domain while a reverse proxy still holds a perfectly valid certificate for it. Both situations put the most important part of a feature outside the request that appears to finish it.

In the last planned Waitlify milestone I wanted to make those boundaries observable. A useful release rehearsal needed to tell me which dependencies were reachable, whether the current tenant still controlled a hostname and whether a registration actually reached a mailbox. It also needed to run without sending a message to an external address.

## What We Are Building

Waitlify is a Django and React application for publishing waitlists. Owners can collect structured answers, review registrations and optionally configure test reservations. An owner dashboard and a visitor page can share a codebase while having very different security requirements.

I built a [disposable Compose environment](https://github.com/sthefanoc/waitlify/blob/feat/production-readiness/compose.smoke.yml) with PostgreSQL, separate Redis services for caching and queueing, Mailpit and three processes from the same application image. A one-shot migration process prepares the database before the API, worker and scheduler start. The browser connects to Gunicorn on a loopback port. Vite is absent from the running stack, so a missing production asset or a broken deep link can fail the test.

The environment supplies its own settings. That detail matters on a developer laptop where an existing environment file might point at an SMTP relay or a configured Stripe sandbox. A clean database also makes it possible to check a specific owner’s first registration without depending on previous activity.

## Architectural Decisions

I chose a single virtual machine per environment as the initial deployment target. The [decision record](https://github.com/sthefanoc/waitlify/blob/feat/production-readiness/docs/decisions/0012-release.md) compares two similarly priced instances and records the assumptions behind the estimate. The most important cost is operational. Whoever owns that machine also owns patching, backups, disk monitoring and recovery when a volume becomes unavailable.

The [multi-stage build](https://github.com/sthefanoc/waitlify/blob/feat/production-readiness/Dockerfile) compiles TypeScript and bundles React in a Node stage. The Python stage receives the resulting files and runs under an unprivileged numeric user. This keeps dashboard and campaign assets aligned with the server that interprets their API requests. Workers carry a few static files they never use, a trade I accepted to simplify promotion and rollback.

Another decision concerned custom domains. The earlier design considered synchronizing a list of eligible hostnames to the edge. That would have introduced a second copy of authorization state and a failure mode when synchronization stopped. Caddy can instead ask the application for permission before obtaining a certificate. This puts the database on the issuance path and makes its availability relevant to new TLS handshakes.

## Implementation

The [routing middleware](https://github.com/sthefanoc/waitlify/blob/feat/production-readiness/apps/api/modules/campaigns/routing.py) looks up a verified mapping for an active, published campaign. It then applies the existing lease and subscription checks. Both certificate authorization and visitor routing use the result.

```python
def certificate(request):
    host = request.GET.get("domain", "")
    if request.method == "GET" and (host in settings.ALLOWED_HOSTS or authorized(host)):
        return HttpResponse(status=204)
    return HttpResponse(status=403)
```

The exact application host is eligible even when no campaign exists. Every other name needs a live mapping. The callback is available on the private service address. The [edge configuration](https://github.com/sthefanoc/waitlify/blob/feat/production-readiness/Caddyfile) blocks external requests to the internal path and requires the TLS server name to agree with the HTTP host.

A certificate can remain cached long after a campaign is unpublished. Rechecking authorization on each request prevents that certificate from keeping a page online. I also added an hourly budget for managed claims. A simultaneous domain quota alone leaves a loophole because deleting a managed name permanently retires it and frees a slot for another claim. The new budget covers repeated claims while still allowing owners to remove a mapping.

For operations I separated three questions. Liveness asks whether the API can answer. Readiness adds a database query and a ping to each Redis service. A [management command](https://github.com/sthefanoc/waitlify/blob/feat/production-readiness/apps/api/modules/health/management/commands/check_backlog.py) asks whether scheduled work is overdue.

```python
cutoff = now() - timedelta(minutes=10)
```

The command counts old verification deadlines, payment checks and pending or sending mail. It emits aggregate counts and exits unsuccessfully when any count is positive. This makes it suitable for a scheduled monitor without adding a public endpoint that exposes tenant activity. An empty queue still cannot prove that Beat is alive, so a separate scheduler check remains important.

## Challenges and Solutions

Running the actual image surfaced an unexpected filesystem assumption. Gunicorn attempted to create a control socket under a directory the runtime user could not write. The HTTP server still responded. Looking only at a successful readiness check would have missed the error. I disabled the unused control socket and retained the restricted user.

The readiness regression test uncovered a different assumption. The pytest configuration substitutes a local-memory cache so tests can clear throttle state safely. That backend has no Redis location. The first failure happened before the simulated Redis exception. Supplying a test location and replacing the ping method let the test exercise the intended failure while keeping it independent of the developer’s cache.

## Testing and Validation

The [Chromium journey](https://github.com/sthefanoc/waitlify/blob/feat/production-readiness/apps/web/journey.e2e.js) creates two independent owner sessions. The first owner publishes a campaign with a short-text question. A visitor answers through a managed hostname. The test checks the registration count, an exported email address and the message captured by Mailpit. The second owner receives a 404 when requesting the first owner’s private resources.

I also exercised unavailable payment configuration. The dashboard displays a general retry message for the failed onboarding request. Checking the HTTP response separately lets the test distinguish a deliberate service-unavailable response from an unrelated UI error. This exercise says nothing about the outcome of a hosted Stripe transaction.

The local run passed 309 Python tests and 160 frontend tests. I restored a PostgreSQL dump into a second database and counted the synthetic lead. A separate smoke check used an ephemeral local certificate authority and verified rejection of a mismatched host. It skipped public trust validation. Django reported two deployment warnings about HSTS subdomains and preload, both deferred until the deployment domains are known.

## Lessons Learned

The most useful assertions included a second observation after the initial success. A mailbox confirmed delivery beyond the HTTP receipt. An unauthorized session tested the boundary around an otherwise working report. A restored database showed that a backup could be read by PostgreSQL. Each observation has a limited scope, and recording that scope makes the results useful during a release review.

## Next Steps

The next step is an operator-approved staging rehearsal. I would measure recovery time, test certificate renewal against an authorized domain, verify SMTP authentication and exercise Stripe’s hosted sandbox flows. A manual accessibility review should include keyboard and screen reader navigation through the complete owner and visitor journeys. Those checks remain release gates in the [milestone record](https://github.com/sthefanoc/waitlify/blob/feat/production-readiness/docs/milestones/12-production-readiness-security-and-deployment.md).
