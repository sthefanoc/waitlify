---
title: "Reliable waitlist email with Django, PostgreSQL and Celery"
description: "How Waitlify keeps registration independent of SMTP, schedules an opt-in launch and handles uncertain email delivery."
date: "2026-12-15"
tags:
  - Django
  - React
  - PostgreSQL
  - Celery
  - Software Engineering
status: draft
---

# Reliable waitlist email with Django, PostgreSQL and Celery

## Introduction

A visitor joins a waitlist, closes the page and checks their inbox. There are already two independent questions for the application to answer. Did the registration succeed? Did the mail server accept the receipt? A slow connection can make those questions look like one problem, especially when a visitor tries again before the first response arrives.

Waitlify already protected the registration transaction against concurrent submissions. Adding email meant extending that guarantee across a boundary where database transactions have no authority. An SMTP server can accept a message just before the worker loses its connection. Retrying immediately could put two receipts in the same inbox.

I used that failure case to decide what evidence the application needs to keep and what the dashboard can honestly report.

## What We Are Building

A new registration creates a receipt. A second checkbox gives the organizer permission to send one announcement when the campaign launches. Visitors can decline the announcement and still join. If they change their minds, they can use a link in the receipt without opening an account.

The [campaign email panel](https://github.com/sthefanoc/waitlify/blob/2b381b66779e2b9d1a9577f9c7fdffc355a2643a/apps/web/src/features/campaigns/Email.tsx) shows the current eligible audience, a local date and time control and delivery counts. Owners can change or cancel their selection until dispatch starts. A successful submission records a schedule. The dashboard reports SMTP acceptance separately, and neither event proves that a recipient read the message.

Password resets use the same worker. Those messages have a different eligibility rule because a password change while the request is waiting should invalidate the request.

## Architectural Decisions

The first design question was whether to send automatically at the public countdown date. The existing date has day precision. An organizer could change it while editing a page or choose to hide the countdown altogether. Giving that field a second purpose would make a routine content edit capable of contacting everyone on the list.

I kept the launch schedule separate. The owner selects a specific instant, and the browser converts local time to an ISO timestamp. PostgreSQL stores the schedule alongside the campaign. When the worker acquires the campaign lock, it selects registrations that existed at the scheduled cutoff. This detail matters after a broker interruption. Someone who joined during the delay should not appear in the original audience.

The second decision concerned the gap between committing a registration and publishing a task. A Django on-commit callback would avoid sending for a rolled-back transaction. The process could still exit between the commit and publication. Instead, the database stores the work itself. Celery Beat periodically asks a worker to inspect committed rows. The broker carries an instruction with no recipient arguments. A later sweep can discover anything a missed tick left behind.

The trade-off is visible latency. Even a healthy installation can wait for the next ten-second tick. For these workflows I preferred that delay to a separate recovery mechanism for missed publications.

## Implementation

The [registration service](https://github.com/sthefanoc/waitlify/blob/2b381b66779e2b9d1a9577f9c7fdffc355a2643a/apps/api/modules/leads/services.py) already distinguishes a newly created registration from a duplicate. That branch provides a natural place to record the receipt.

```python
if created:
    for row in rows:
        row.lead = lead
    Answer.objects.bulk_create(rows)
    lead.delivery_set.create(kind="confirmation")
```

The surrounding transaction covers the lead, answer snapshots and delivery. A database constraint also makes the pair of lead and message kind unique. Submitting an existing address again cannot replace the original consent choice or undo a later unsubscribe.

The [worker](https://github.com/sthefanoc/waitlify/blob/2b381b66779e2b9d1a9577f9c7fdffc355a2643a/apps/api/modules/notifications/tasks.py) claims one pending delivery at a time. PostgreSQL lets concurrent workers skip locked candidates. The claim commits before the worker tries to hand off a message.

```python
if job:
    job.state = "sending"
    job.due = now() + timedelta(minutes=5)
    job.attempts += 1
    job.save()
    return job.pk
```

A second transaction loads the claim and the current recipient. It checks publication, retention and consent again. For launch mail it also checks withdrawal. That transaction holds locks through SMTP submission, which gives a concurrent unsubscribe and a send a defined ordering. A slow SMTP connection can delay another operation on the same campaign. This is an important cost to measure as audiences grow.

The delivery row points to a lead or account. It carries no copy of the address or rendered body. Deleting a lead removes the associated deliveries, and a worker looking up a missing claim has nothing to send. Password resets carry a keyed fingerprint of account state. The worker compares the current value before generating a link from the configured frontend origin.

## Challenges and Solutions

During review I found a distinction between two names that look interchangeable in development. The owner manages campaigns by an internal name, while visitors see a public brand. Email now uses the brand. I repeated the capture test with different values for the two fields and checked the escaped ampersand in the HTML alternative alongside the literal character in plain text.

Consent presented a similar distinction. Earlier participants had agreed to waitlist administration. There was no record of permission to receive a launch announcement. Historical rows retain their original version and stay outside the new audience. For current registrations the optional choice defaults to false. A signed link opens a confirmation screen, and a deliberate POST records withdrawal. A preview service fetching the page cannot unsubscribe a visitor by opening the URL alone.

The hardest failure to explain is a worker disappearing after SMTP submission. An abandoned claim becomes unknown after five minutes. That may leave an unsent message unresolved if the worker died early. It also prevents an automatic duplicate when the server accepted the message. A connection failure before submission has a different outcome. The worker can retry after 30, 60 and 120 seconds, with four attempts in total.

## Testing and Validation

I ran the [delivery tests](https://github.com/sthefanoc/waitlify/blob/2b381b66779e2b9d1a9577f9c7fdffc355a2643a/apps/api/modules/notifications/tests/test_delivery.py) with PostgreSQL. They cover rollback, stale claims, retry exhaustion, historical consent, cross-owner access and changes between expansion and submission. The full local suites passed with 257 backend tests and 151 frontend tests. Schema validation caught a duplicate serializer name shared with analytics. Giving the email summary its own name resolved the warning.

For the integration run I used two independent authenticated sessions, anonymous submissions and a local Mailpit instance. Four submissions produced three receipts because one address appeared twice. One visitor declined launch email and another unsubscribed. After scheduling, cancelling and changing the time, I observed one launch message for the remaining recipient.

I then stopped the broker and mail capture service. Registrations still succeeded because the throttle cache ran separately. I deleted one registration and aged another past retention. When the broker returned, the eligible receipt encountered a connection failure. After Mailpit restarted, the second attempt succeeded. Only that receipt appeared for the test group.

## Lessons Learned

The most useful operational distinction was whether the worker had evidence that submission failed. A retry counter alone cannot express uncertainty. Recording an explicit unknown state makes it possible to explain why automatic retries stopped and what evidence an operator needs before intervening.

The tests also made the separation of the two Redis instances worthwhile. A broker outage would have blocked the registration endpoint through its throttle dependency if both functions depended on the same process.

## Next Steps

The next planned milestone covers Stripe Connect and payment processing. The question I will carry forward is how to distinguish an application decision from an external acknowledgement. A payment attempt will need its own identity and evidence of success before it can change a registration’s status.
