# 0009 — Direct charges for optional test reservations

## Context

Each creator sells their own reservation. Waitlify needs a verified outcome and a durable capacity decision across two systems without a distributed transaction. This milestone is sandbox only.

## Decision

Use stripe-python 17.1.0 and the v1 controller properties for accounts with a full Stripe Dashboard, Stripe requirement collection and Stripe responsibility for connected account negative balances. The connected account pays processing fees. This configuration follows the [controller mapping](https://docs.stripe.com/connect/migrate-to-controller-properties) for Standard-like accounts. Stripe collects onboarding details through [hosted links](https://docs.stripe.com/connect/hosted-onboarding). Only the authenticated owner can request a fresh single-use link. Both return paths lead back to the app. Refresh status explicitly. The platform checks active card capability, charges and payouts, isolates tenants, protects credentials and handles recovery and support.

Use [direct charges](https://docs.stripe.com/connect/direct-charges) with hosted Checkout in the seller's account context. Omit application fees. Each attempt retains its original seller and price. Refund and dispute operations belong in the connected Dashboard. Waitlify suspends eligibility on any observed refund or dispute, including partial refunds. The seat stays allocated for manual review. No automatic reinstatement, refund issuance or account replacement.

## Alternatives and consequences

Express or Custom configurations would put more support or risk management on this platform. Embedded onboarding and card entry would require more client integration. Destination charges and separate charges and transfers would make the platform responsible for additional balance, reversal and settlement workflows. Direct charges instead require connected event delivery and account-scoped reads. Verify platform country, account configuration, settlement currency minimums and permissions in a sandbox before relying on the integration. This is a design choice for this project, not an assessment of legal obligations.

The campaign lock serializes pricing, capacity and deletion. A pending lead consumes a place. The verified Session and expanded PaymentIntent determine eligibility. Signed events prompt a new read and periodic scans repair missed events. A revision guards against stale responses. During an outage capacity can remain held beyond the three-hour Checkout lifetime. Refusing speculative release avoids overselling. Prior links may stop rendering after campaign revocation, but workers continue settling attempts. Published forms can reveal that a paid checkout is unavailable for a particular address. Throttling and an opaque browser capability limit access, but email ownership verification and abuse protection remain deployment concerns.

## Data policy

Keep synthetic sandbox data only. Purge lead identifiers, answers and deliveries with the existing 180-day policy. A deleted lead leaves a detached payment without name, email or answers. Drop return paths once a session is stored or recovery closes. Purge resolved attempts after 180 days from creation and event IDs after 30 days. Unresolved attempts remain until reconciled and require operator review if access is lost. The owner link persists until user deletion. Provider records have their own lifecycle. Review financial retention and erasure obligations before any production use.
