# 0010 Independent platform subscriptions

## Context

Creators pay for scale. Their visitors pay the creator independently. Charging for export or removing access to reservation history could obstruct recovery and portability.

## Decision

Offer two concurrent launches and 500 retained leads for evaluation. US$19 monthly buys 25 active campaigns and 25,000 retained leads. These are provisional product assumptions for a portfolio sandbox. They give a single creator room for multiple launches without introducing metered invoices. Drafts, archived campaigns, questionnaires, analytics, export, email and Connect remain available on both tiers.

Use stripe-python 17.1.0 with [subscription Checkout](https://docs.stripe.com/api/checkout/sessions/create), [Customer Portal](https://docs.stripe.com/billing/subscriptions/customer-portal) and [subscription events](https://docs.stripe.com/billing/subscriptions/webhooks). One dedicated platform customer per owner. Store only identifiers and lifecycle fields. Accept one configured recurring item. Unexpected products or multiple open subscriptions require operator investigation. Keep the last verified deadline during failures.

No trial is offered. Verified trialing and active subscriptions grant Pro through the item deadline capped by any earlier cancellation. A failed renewal observed as past_due after active grants up to 72 hours from the prior deadline, bounded by the new period and observation plus 72 hours. Repeated notices cannot extend grace. Successful renewal refreshes the grant. Incomplete, unpaid, paused, canceled or expired access defaults to Free. The portal schedules cancellation. Cancellation at term returns the customer to Free and permits a new Checkout.

## Alternatives and consequences

A separate entitlement table or mutable usage counters could drift from subscription dates and normal deletions. Compute from the owner snapshot and actual rows under PostgreSQL locks. This serializes writes for a busy owner. Stripe reads under the subscription lock may delay admissions during provider trouble. Monitor contention before increasing quotas. A provider outage across renewal may temporarily restrict access until reconciliation.

Existing accounts require no backfill. Over-limit active pages keep serving. Each quota independently blocks growth until below its limit. Pausing frees an active slot. Lead deletion and retention release lead slots. No change to original reservation settlement or the 180-day lead policy.
