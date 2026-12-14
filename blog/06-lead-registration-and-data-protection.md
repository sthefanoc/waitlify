---
title: "How Waitlify accepts the last place on a waitlist"
description: "Using Django, PostgreSQL and React to handle concurrent waitlist registrations, preserve answer history and limit membership disclosure."
date: "2026-12-14"
tags:
  - Django
  - PostgreSQL
  - React
  - Software Engineering
status: draft
---

# How Waitlify accepts the last place on a waitlist

## Introduction

Imagine two visitors completing the same form. One has already clicked Join and lost the connection before seeing a confirmation. The other has a different email address. The campaign has one place left. Meanwhile, its owner can change an option, lower the limit or unpublish the page.

Each of those actions was straightforward in isolation. The hard part of adding registration to Waitlify was deciding what a visitor could reasonably expect when they happened together. Even the wording of the confirmation mattered. A message like “You already joined” would let someone test whether an address appeared on a specific waitlist.

I started with two questions. What must be true at the moment a registration becomes durable? And what should someone holding a public link be able to learn from the response?

## What We Are Building

Waitlify owners can already design a public page and write a questionnaire. The new form collects a name, an email address, answers and explicit consent. Campaigns without questions use the same endpoint. Owners can also set a maximum number of registrations or leave the field blank.

The [React form](https://github.com/sthefanoc/waitlify/blob/4949b8eaeeef368913953d7fba0317c9c30a945f/apps/web/src/features/campaigns/Registration.tsx) reads native controls with FormData. A multiple-choice question uses all selected values. A yes-or-no answer becomes a JSON boolean. The difference between an unanswered question and a deliberate No survives the trip to Django.

The form disables its fieldset during submission. A temporary failure lets visitors retry with their input intact. A receipt removes the controls. The application writes no draft to browser storage. Reloading after an owner edit can therefore cost visitors some typing, a deliberate trade-off for a form that may be used on a shared device.

## Architectural Decisions

The [campaign model](https://github.com/sthefanoc/waitlify/blob/4949b8eaeeef368913953d7fba0317c9c30a945f/apps/api/modules/campaigns/models.py) already gave us a useful point of coordination. Owner updates and questionnaire replacements acquire a row lock on the campaign. Registration can join that same ordering by taking the lock before checking availability.

Consider two database transactions that each count nine leads against a limit of ten. Both can conclude there is room. A unique constraint on campaign and email permits both inserts when the addresses differ. Locking the common parent gives the second transaction a chance to observe the first commit before counting. Different campaigns have different parent rows.

There is a cost. Every registration for a particular campaign waits behind other writers on that row. A capped campaign also pays for a count. An atomic counter could avoid repeated counting, but every deletion path would then have to maintain it. I chose to keep the lead rows as the source of truth until measurement gives us a reason to take on that extra responsibility.

## Implementation

The [registration service](https://github.com/sthefanoc/waitlify/blob/4949b8eaeeef368913953d7fba0317c9c30a945f/apps/api/modules/leads/services.py) performs the public lookup inside an atomic transaction. The query combines the current slug, publication key and active state. A visitor with an old browser tab has to pass that lookup again when submitting.

The next few lines establish the order of decisions.

```python
    current = snapshot(campaign.questions.all())
    if revision != current["revision"]:
        return "stale"
    rows = validated_answers(current["questions"], answers)
    if campaign.capacity is not None and campaign.leads.count() >= campaign.capacity:
        return "full"
    lead, created = campaign.leads.get_or_create(email=email, defaults={"name": name})
```

The revision comes from the same ordered document the questionnaire editor uses. Reordering questions changes the digest even if every label stays the same. The server checks the digest and then validates answers against the definitions it just loaded. Knowing a current digest grants no authority to provide different questions.

The answer validator builds a dictionary keyed by submitted question UUID. Comparing its size with the submitted array catches repeated identifiers that dictionary construction would otherwise hide. Walking the campaign definitions consumes recognized keys and detects missing required answers. Any keys left over are invalid, whether they came from a deleted question, another owner or a typing mistake.

Only the transaction that creates a lead inserts answers. The [database models](https://github.com/sthefanoc/waitlify/blob/4949b8eaeeef368913953d7fba0317c9c30a945f/apps/api/modules/leads/models.py) enforce uniqueness for the normalized address within a campaign and for each historical question within a lead. An exception while inserting answers rolls back the lead as well.

## Challenges and Solutions

One subtle problem was the order of the capacity and duplicate checks. Suppose a full campaign returned a receipt for an existing address and a conflict for a new one. Anyone able to submit a valid form would have a membership test. Returning the full response first gives everyone the same result. A person retrying after taking the last place can therefore see a full message. Their original registration remains intact. Idempotency here describes the stored effect, while the public response depends on current availability.

Another problem came from editable choices. If a visitor selected “Weekly” and the owner later replaced it with “Monthly”, a saved array index would change meaning. Even a permanent question UUID would be insufficient. Each answer now carries the original definition, ordered options and position alongside its value. Deleting the live question leaves the snapshot alone. This duplicates some text, but lets us remove a lead and its complete answer history together without managing shared versions.

Keeping historical meaning also means retaining potentially sensitive text. The [operating policy](https://github.com/sthefanoc/waitlify/blob/feat/lead-registration/docs/api/registrations.md) limits the purpose to the waitlist, asks organizers to avoid sensitive prompts and provides for verified early removal. The purge command deletes records after 180 days. Deployment still has to schedule and monitor that command.

## Testing and Validation

The [PostgreSQL tests](https://github.com/sthefanoc/waitlify/blob/4949b8eaeeef368913953d7fba0317c9c30a945f/apps/api/modules/leads/tests/test_registration.py) synchronize two workers at a barrier. One case sends two spellings of the same address with room available. Both requests receive a receipt and the database contains one lead. Another case uses different addresses and a single place. One request succeeds and one receives a conflict. Both cases check the number of stored answers.

I also forced the answer insert to fail and checked that no lead survived. A separate test edits choices and deletes the questionnaire before inspecting the original snapshot. These checks exercise failure paths that a successful browser submission cannot demonstrate.

The local suites passed 241 backend and 145 frontend tests. I used Playwright with Chrome at widths of 1,280 and 375 pixels, with independent owner sessions and anonymous visitors. The existing local server initially rate-limited account creation. Fresh development processes let me repeat the exercise with the normal limits in place. The browser flow covered all five question types, keyboard submission, retries, exhausted capacity and revocation while a page was open.

## Lessons Learned

A public response is part of the privacy design. Two individually reasonable branches can reveal information when compared. Testing the same inputs across capacity states made that visible. Generic responses still leave timing differences, and checking a consent box cannot verify control of a mailbox.

The other useful distinction was between information needed to validate a submission today and information needed to interpret it later. The revision handles the first problem. The saved definition handles the second.

## Next Steps

The next milestone will bring owner-facing lead browsing, exports and analytics. Those reads will need to start from an authorized campaign and interpret answers using the saved definitions. Exports will also introduce copies outside the database, which makes retention and access decisions worth revisiting before the first download.
