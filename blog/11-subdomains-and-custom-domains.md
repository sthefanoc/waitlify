---
title: "Who owns this hostname? Routing multi-tenant campaigns with Django"
description: "How Waitlify uses PostgreSQL constraints, Celery DNS checks and expiring claims to serve React campaigns safely across domains."
date: "2026-12-15"
tags:
  - Django
  - React
  - PostgreSQL
  - DNS
  - Software Engineering
status: draft
---

# Who owns this hostname? Routing multi-tenant campaigns with Django

## Introduction

Imagine opening a waitlist, spending a few minutes answering a questionnaire and then submitting it. While you were typing, the company moved its launch page to another campaign. Which campaign receives your answers?

A lookup by hostname at submission time could send them to the new campaign. Saving the original campaign identifier in the form solves only half the problem. The old campaign might have lost permission to use the hostname in the meantime. I wanted Waitlify to reject the submission in either case and let the visitor reload.

That small scenario shaped the entire feature. It gave me a way to evaluate DNS verification, routing, database constraints and even the URL that React uses when posting a form.

## What We Are Building

Waitlify creators can claim a label in a managed zone or connect a hostname they control. The campaign dashboard shows the account allowance, the current mapping and instructions for proving ownership. A creator can check progress, retry verification or remove a mapping. Publishing the underlying campaign remains a separate action.

The original publication URL contains a slug and a random publication key. Keeping that address canonical preserves links in existing messages. It also provides a way to keep accepting registrations while DNS changes propagate. The new hostname serves the public experience at its root. Visitors can share that address directly.

## Architectural Decisions

Managed and custom names have different histories. Waitlify chooses who receives a managed name. A short label could appear on a conference poster, and that poster could outlive the campaign. Once issued, the label stays in a small registry even when its campaign disappears. This consumes names over time. For a portfolio project, that cost is easier to understand than the consequences of silently directing visitors to a different creator.

A custom domain can legitimately change owners. Reserving a name at the moment somebody types it into a dashboard would give the first requester an easy way to prevent the actual owner from joining. Instead, multiple campaigns can hold pending challenges. PostgreSQL decides which verified mapping can exist.

The [campaign models](https://github.com/sthefanoc/waitlify/blob/feat/campaign-domains/apps/api/modules/campaigns/models.py) express this distinction with a conditional constraint.

```python
models.UniqueConstraint(
    fields=["hostname"], condition=models.Q(verified=True), name="one_verified_host"
),
```

A second constraint limits each campaign to one row of each kind. Account allowances cut across campaigns, so allocation also uses the [billing policy](https://github.com/sthefanoc/waitlify/blob/feat/campaign-domains/apps/api/modules/billing/policy.py). Acquiring the owner lock before counting prevents two different campaigns from consuming the final slot simultaneously. These mechanisms address separate races. Two creators can compete for the same name even when both have plenty of quota.

## Implementation

For custom domains the creator publishes a TXT record with a challenge UUID and a CNAME pointing to the campaign ingress. The two records answer different questions. The TXT value ties the DNS change to one specific request. The CNAME indicates where visitors should go. Checking both avoids treating an old routing record as sufficient proof.

The [Celery task](https://github.com/sthefanoc/waitlify/blob/feat/campaign-domains/apps/api/modules/campaigns/tasks.py) performs bounded queries outside a database transaction. A challenge starts with a one-day deadline. A successful verification grants two hours of routing eligibility, with another check due in thirty minutes. Periodic scans pick up due records, including work missed if immediate enqueueing failed.

A DNS response can arrive after a creator removes the record or starts another challenge. I used a filtered update to make a delayed response harmless.

```python
current = CampaignDomain.objects.filter(pk=pk, proof=row.proof, check_at=row.check_at)
```

Django evaluates that filter when the worker issues the update. By then a newer check may already have advanced the schedule. A removed mapping has no matching primary key. A replacement challenge has a different proof. The task also checks expiry before granting access. Confirmed loss of evidence on a verified mapping requires a fresh challenge.

Serving a page involves another independent decision. The [host middleware](https://github.com/sthefanoc/waitlify/blob/feat/campaign-domains/apps/api/modules/campaigns/routing.py) first asks Django to validate the normal application host. Other names must match an eligible mapping with a published campaign. The middleware serves the built HTML with a canonical link and a short metadata value derived from the publication path. React uses that value to load the public component without starting the dashboard router.

The anonymous API accepts only the current campaign path and its registration endpoint on that host. The existing registration service still handles consent, question revisions, duplicate detection and capacity. Once it locks the campaign, it checks the mapping again.

```python
if domain_id:
    mapping = get_object_or_404(
        campaign.domains.select_for_update(), pk=domain_id, verified=True
    )
    if not live(mapping):
        raise Http404
```

Here the identifier comes from server-side host resolution. This [registration check](https://github.com/sthefanoc/waitlify/blob/feat/campaign-domains/apps/api/modules/leads/services.py) closes the interval between accepting a request at the middleware and admitting the lead inside a transaction.

## Challenges and Solutions

Payment recovery exposed an important browser boundary. The existing Checkout flow stores a private retry token in session storage. A visitor starting on a custom hostname and returning to the dashboard origin would lose access to that token because browser storage is scoped by origin.

The [public canvas](https://github.com/sthefanoc/waitlify/blob/feat/campaign-domains/apps/web/src/features/campaigns/PublicPage.tsx) handles paid campaigns by offering a link to the canonical page before collecting registration data. That adds a click. It keeps the token on the same origin throughout Checkout and avoids putting sensitive recovery information into a URL. Free registrations stay on the alias.

DNS introduces a different timing problem. If a worker stops running, a stored verification flag can remain true indefinitely. Evaluating the deadline on each request bounds that failure. A prolonged outage can consequently interrupt a legitimate custom page. The dashboard can still expose the original campaign link while the operator restores verification. Recursive DNS caches also affect when a record change becomes visible, so removing the mapping directly is the fastest way to stop routing.

## Testing and Validation

The [domain tests](https://github.com/sthefanoc/waitlify/blob/feat/campaign-domains/apps/api/modules/campaigns/tests/test_domains.py) use PostgreSQL and independent authenticated sessions. Concurrent requests race for a shared label and for an account’s last slot. Simulated DNS responses let the tests change proof between owners and check the original form endpoint after reassignment. The tests also exercise an expired lease, resolver failure and a deletion during a lookup.

For a local integration check I served the built React application from a loopback Django server with a managed Host header. I retrieved the page and both assets, checked that another campaign returned 404 and submitted a registration. A Celery worker connected to a separate Redis queue processed the delivery, and Mailpit captured the receipt. The first run left a database connection open during cleanup. Disabling persistent connections in the temporary harness allowed the repeated check to finish cleanly.

These results cover application routing and local delivery. Public DNS propagation, certificate issuance and Stripe’s hosted flows still need authorized provider testing.

## Lessons Learned

Writing down the lifetime of each identifier made the design easier to review. A managed name survives campaign deletion. A publication key can change while the campaign survives. A challenge can expire while the subscription remains healthy. A receipt token belongs to a browser origin. Each of those facts leads to a different validation point.

## Next Steps

The [infrastructure decision](https://github.com/sthefanoc/waitlify/blob/feat/campaign-domains/docs/decisions/0011-domains.md) describes a DNS-only zone and a Caddy ingress with an explicit certificate allowlist. A later production-readiness milestone can exercise issuance and renewal against an authorized test zone, measure the impact of resolver outages and verify browser isolation across real HTTPS origins.
