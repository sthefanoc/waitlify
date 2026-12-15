---
title: "Holding the last waitlist seat through Stripe Checkout"
description: "How Waitlify uses Django, PostgreSQL and Stripe Connect to reconcile paid reservations without trusting browser redirects."
date: "2026-12-15"
tags:
  - Django
  - Stripe Connect
  - PostgreSQL
  - React
  - Software Engineering
status: draft
---

# Holding the last waitlist seat through Stripe Checkout

## Introduction

Imagine two visitors opening the same waitlist a second apart. One seat remains. The first visitor leaves the site to enter payment details. While they are deciding whether to continue, the second visitor submits the form. Who owns the seat?

For a free waitlist, Waitlify answered that question inside one PostgreSQL transaction. A successful registration consumed capacity and created an instruction to send a receipt. Adding a hosted payment page introduced an interval during which a visitor could have a legitimate claim on the last seat without having earned a confirmation.

I wanted to keep that interval visible in the application. It affects the numbers a campaign owner sees, which visitors receive launch announcements and what happens when a provider request times out.

## What We Are Building

An owner can enable a one-time reservation price for a campaign after connecting an eligible Stripe account. The visitor sees the amount before submitting the questionnaire. The application holds a place and opens Stripe Checkout in the same tab. Returning visitors can check their status or resume an open checkout.

This iteration runs in test mode. Free campaigns still use the existing registration flow. A campaign can switch back to free while a visitor has an open session. The earlier attempt keeps the price and seller that applied when the visitor submitted it.

The owner list distinguishes pending, paid, free, refunded and disputed registrations. A pending row explains why a seat is unavailable even when the number of confirmed registrations is below capacity. That distinction also matters to anyone downloading a CSV for outreach.

## Architectural Decisions

I chose [direct charges](https://docs.stripe.com/connect/direct-charges) with hosted Checkout. Each campaign belongs to one owner, and each owner can have one connection. The seller gets a full Stripe Dashboard. Stripe collects onboarding requirements. The account pays processing fees and Waitlify takes no application fee.

That choice changes how recovery works. A platform worker needs to know which account owns the Checkout Session. Looking up the campaign's current configuration would make historical reconciliation depend on settings that can change. The [payment model](https://github.com/sthefanoc/waitlify/blob/feat/stripe-reservations/apps/api/modules/payments/models.py) snapshots the connected account, campaign UUID, amount and currency for every attempt.

I considered destination charges. They would put more settlement and reversal work on the platform. The direct model fits the single-seller transaction, at the cost of needing connected account events and continued access to the seller's records. Losing that access can leave an unresolved hold. The [decision record](https://github.com/sthefanoc/waitlify/blob/feat/stripe-reservations/docs/decisions/0009-stripe-connect.md) describes the operational consequences.

The other important choice was where to keep recovery work. PostgreSQL already protects the last seat. It can also record when the next reconciliation is due. A recurring Celery task scans those timestamps. A process can die between committing the registration and contacting Stripe without losing the instruction to finish the work.

## Implementation

The [registration service](https://github.com/sthefanoc/waitlify/blob/feat/stripe-reservations/apps/api/modules/leads/services.py) locks the published campaign and validates the questionnaire revision. The visitor echoes the displayed price. This gives the server a way to reject a stale form if the owner changed the offer while someone was answering questions.

```python
actual = Quote(campaign.price).data if hasattr(campaign, "price") else None
if price != actual or bool(price) != bool(token):
    return "stale"
```

For USD and EUR the amount represents cents. For JPY it represents whole yen. JSON floating-point values and booleans fail validation. A database constraint independently enforces the supported currencies and amount bounds. Formatting a decimal for display is a client concern.

The paid branch stores the answers, pending lead and payment in one transaction. The service returns to the view before making network requests. Keeping a database lock open across hosted checkout would block unrelated registrations and tie up a database connection for a human decision.

There are three different identifiers involved in a retry. The browser generates a random capability and keeps it in session storage. The server stores a digest so someone who knows the visitor's email cannot use it to resume checkout. A payment UUID identifies the operation sent to Stripe. Finally, Stripe supplies a session reference for subsequent reads. None of those values needs to identify the visitor by name.

Inside the [Stripe adapter](https://github.com/sthefanoc/waitlify/blob/feat/stripe-reservations/apps/api/modules/payments/provider.py), the request options carry two important pieces of information.

```python
options = {"stripe_account": payment.account}
```

Creation adds the attempt identity to those options.

```python
options={**options, "idempotency_key": str(payment.pk)},
```

The session expiration derives from the original creation timestamp. Recalculating it relative to each retry would change the parameters of an operation that is supposed to be identical.

## Challenges and Solutions

A timeout during session creation is ambiguous. Stripe may already have accepted the request. Retrying the same operation helps while the [provider's idempotency key](https://docs.stripe.com/api/idempotent_requests) remains valid. It would be unsafe to rely on that key indefinitely.

Waitlify stops issuing create requests after two hours. Following a short grace period, recovery searches the seller's sessions within the creation window for the original reference. A match recovers the session. A completed search with no match closes the failed attempt. A failed search leaves the hold in place. This last distinction prevents an outage from turning into an inventory error.

Event ordering presents another ambiguity. A valid signature establishes who sent a message. It cannot establish that the message is the latest account of what happened. The webhook records the event ID and advances the next check. The worker retrieves the current Session, PaymentIntent and charge, then validates the reference, currency, amount and payment outcome.

There is a second ordering problem inside Waitlify. A worker could finish an older request after another worker processed a refund. The [reconciliation transaction](https://github.com/sthefanoc/waitlify/blob/feat/stripe-reservations/apps/api/modules/payments/tasks.py) compares revisions under a row lock.

```python
if not payment or payment.revision != snapshot.revision:
    return
```

A newer event or committed result invalidates the older snapshot. When a payment first qualifies, the same transaction updates the lead and creates a unique confirmation delivery. The email worker checks eligibility again before sending. A later dispute can therefore stop a queued announcement.

## Testing and Validation

I used a PostgreSQL concurrency test to race two anonymous submissions for one place. The expected result was one checkout response, one conflict, one lead and one payment. The [payment tests](https://github.com/sthefanoc/waitlify/blob/feat/stripe-reservations/apps/api/modules/payments/tests/test_payments.py) also exercise signed webhook bodies, duplicate delivery, stale responses, authorization failures and recovery after a lost response.

The full local suite passed 273 backend tests and 155 frontend tests. An isolated smoke check used two authenticated sessions, an anonymous registration, a local Redis queue and a Celery worker. Mailpit captured one confirmation for the synthetic recipient. The provider response was simulated. Stripe credentials and the CLI were unavailable, so these results leave hosted onboarding and the actual provider round trip unverified.

## Lessons Learned

The most useful question during review was what each reader means by a registration. Capacity counts holds. Analytics counts confirmed places. A launch message requires consent and eligibility at the scheduled cutoff. Treating all three as the same query would have produced plausible numbers and incorrect behavior.

The same reasoning applies to retention. An expired attempt can lose its lead and answers immediately while a minimal record survives for reconciliation. Keeping the payment separate makes that distinction possible.

## Next Steps

The immediate validation work is a sandbox walkthrough with connected account events, including cancellation, declines and refunds. The next planned milestone concerns creator subscriptions and plan quotas. Those purchases have a different buyer and lifecycle. Keeping reservation attempts independent gives that future work a clear boundary.
