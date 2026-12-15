---
title: "Enforcing owner-wide quotas with Django, PostgreSQL and Stripe Billing"
description: "How Waitlify serializes concurrent admissions, reconciles subscription changes and protects existing reservations during a downgrade."
date: "2026-12-15"
tags:
  - Django
  - React
  - PostgreSQL
  - Stripe Billing
status: draft
---

# Enforcing owner-wide quotas with Django, PostgreSQL and Stripe Billing

## Introduction

Consider a creator with two public waitlists and 499 retained leads. Two visitors submit their details at almost the same time, one on each page. Each campaign still has room. Both requests can observe the same account total, and both can decide that one more registration fits. Without coordination, the account ends up with 501 leads against a limit of 500.

Waitlify already used a PostgreSQL row lock to protect campaign capacity. I wanted to preserve that behavior while adding a second decision that spans every campaign owned by the same person. The difficult part was deciding what should happen when a subscription also changes during registration, particularly when a visitor has already started a paid reservation.

## What We Are Building

The Campaigns screen now offers a plan comparison and a usage summary. Free supports two active campaigns and 500 retained leads. Pro offers 25 active campaigns and 25,000 retained leads for US$19 per month. These are starting assumptions for a sandbox. Evaluating them commercially would require evidence about customer demand and the cost of running campaigns.

Both plans include questionnaires, analytics, export, automated email and optional paid reservations. A creator can pause a campaign to release an active slot. A paused campaign still has leads, so pausing it does nothing to the second allowance. This distinction makes the resource being counted visible to the person managing it.

The [React billing panel](https://github.com/sthefanoc/waitlify/blob/feat/subscription-quotas/apps/web/src/features/campaigns/Billing.tsx) shows usage alongside each allowance. It clamps remaining capacity at zero while preserving the actual count. Seeing three active campaigns against a limit of two explains why pausing just one would still leave no room for a new launch.

## Architectural Decisions

Stripe now participates in two financial relationships. Visitors reserve places with the campaign creator through Stripe Connect. Creators subscribe to Waitlify through a customer on the platform account. Each relationship has a separate webhook endpoint, signing secret and database representation. A customer subscription cannot confirm a reservation.

I chose a single optional [subscription record](https://github.com/sthefanoc/waitlify/blob/feat/subscription-quotas/apps/api/modules/billing/models.py) per owner. It holds the platform customer identifier, current subscription reference, Checkout recovery identifiers and the dates needed to compute access. Existing accounts start on Free without a bulk update or a network request. That also means a developer can run the registration flow locally without Stripe credentials.

A stored boolean for Pro access would require a reliable job to revoke it at precisely the right moment. Instead, each decision checks a deadline. An active subscription with cancellation scheduled keeps its benefits through the verified term. During an outage, the system can continue honoring that term. If the outage spans renewal, the creator may temporarily reach Free limits until a fresh read confirms the next period.

## Implementation

The [policy module](https://github.com/sthefanoc/waitlify/blob/feat/subscription-quotas/apps/api/modules/billing/policy.py) keeps the limits together. The admission check runs inside the caller's transaction.

~~~python
def available(owner, key):
    # Caller holds campaign lock through the write. Serialize across sibling campaigns.
    get_user_model().objects.select_for_update(no_key=True).get(pk=owner)
    record = Subscription.objects.select_for_update().filter(owner_id=owner).first()
    return usage(owner, key) < PLANS[plan(record)][key]
~~~

The user row exists even when the optional subscription record does not. Locking it gives both requests in the opening example a common point of coordination. PostgreSQL's weaker no-key update lock allows foreign key references while still conflicting with another admission taking the same lock.

The first transaction counts 499 leads, writes the new lead and commits. The second transaction can then acquire the owner lock. Under the default read committed isolation level, the subsequent count sees 500. The public API uses the existing full response. Visitors have no need to know how many other campaigns the creator operates.

The order in [registration](https://github.com/sthefanoc/waitlify/blob/feat/subscription-quotas/apps/api/modules/leads/services.py) matters. A pending paid reservation already occupies a slot. A retry with its original capability can recover the existing attempt before the quota check. Applying a new admission check to that recovery could strand the last visitor precisely because their own reservation filled the account.

On the billing side, Checkout uses the configured monthly price. The browser supplies an action. The server obtains the customer through the authenticated owner and verifies the price before creating a new session. The portal handles payment updates and cancellation. Returning from Stripe simply gives the owner an opportunity to refresh the dashboard.

## Challenges and Solutions

An ambiguous Checkout timeout is especially awkward. Stripe may have accepted a request even though Django never received the response. If a transaction rolls back the identifier used to create that request, a retry can look like a new purchase. I separated customer creation from session creation and persisted the initial attempt identifier in advance. When replacing a closed session, the [billing service](https://github.com/sthefanoc/waitlify/blob/feat/subscription-quotas/apps/api/modules/billing/tasks.py) derives a repeatable identifier from the previous attempt and session.

~~~python
row.attempt = uuid.uuid5(row.attempt, row.session)
~~~

Another issue is event ordering. A delayed notification about an unpaid invoice can arrive after the customer has paid. The signed event identifies a customer to refresh. The worker reads current subscriptions while holding the local subscription lock. Replaying an old event therefore causes a fresh evaluation of the same provider state. A periodic scan covers missed notifications and failed processing.

For a previously active subscription that becomes past due, the grace deadline is bounded by the previous term plus three days. Repeated failed collections cannot restart the clock. If the creator exceeds Free limits after grace expires, existing pages and records survive. The normal lead retention schedule continues independently.

## Testing and Validation

The [billing tests](https://github.com/sthefanoc/waitlify/blob/feat/subscription-quotas/apps/api/modules/billing/tests/test_billing.py) use separate PostgreSQL connections and a thread barrier. I reduced each allowance to one for its respective test. Two campaigns competed for activation, then two public registrations competed across different campaigns in a separate case. Each race admitted exactly one request.

I exercised independent authenticated sessions, CSRF rejection, signature validation, duplicate delivery, broker failure, price mismatch and Checkout retry. OpenAPI validation exposed a component name shared with lead analytics. Renaming the billing serializer resolved the collision. The frontend suite passed 157 tests, including the new quota and payment recovery cases.

An isolated Celery worker consumed a billing refresh and a mail task through Redis. I verified the subscription update against a mocked provider and found the synthetic receipt in local Mailpit. This exercise covered local task delivery. Hosted Checkout, portal behavior and Stripe CLI forwarding still need a configured test environment.

## Lessons Learned

The most useful design question was which operations consume a new resource. Activation consumes a slot. Editing an active campaign does not. Starting a paid reservation consumes a lead slot. Settling that reservation completes an existing obligation. Separating these cases keeps a downgrade from interfering with work that the application has already accepted.

## Next Steps

The next milestone will explore subdomains and custom domains. Resolving a hostname will add another way to find a public campaign. The admission policy can continue using the owner of the resolved campaign, keeping tenant authorization independent of how a visitor reached the page.
