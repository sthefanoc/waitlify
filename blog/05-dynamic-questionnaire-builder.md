---
title: "Saving ordered questionnaires safely with Django, PostgreSQL and React"
description: "How Waitlify validates dynamic questions, detects stale edits and keeps public previews separate from private campaign configuration."
date: "2026-12-14"
tags:
  - Django
  - PostgreSQL
  - React
  - Software Engineering
status: draft
---

# Saving ordered questionnaires safely with Django, PostgreSQL and React

## Introduction

Imagine opening the same waitlist campaign in two browser tabs. In the first, you move a question about availability to the top. In the second, you finish writing an explanation for a different question and save. Should that second save quietly put availability back at the bottom?

This example guided my implementation of Waitlify’s questionnaire builder. An editor works with individual fields, but the meaning of a save extends to the order and membership of the entire list. Publishing adds another constraint. Visitors can already see a campaign through a revocable link, and a saved questionnaire can become visible immediately. A partially applied edit would be observable outside the dashboard.

## What We Are Building

A campaign owner can add short text, long text, single choice, multiple choice and yes-or-no questions. Each has a label, an optional description and a required flag. Text questions have a character limit. Choice questions have an ordered set of labels. The dashboard lets the owner move each question up or down using native buttons and preview the result in the campaign’s saved theme.

The [React builder](https://github.com/sthefanoc/waitlify/blob/ac02fe0ea4718811c9ea01402db8ab8451b241b2/apps/web/src/features/campaigns/Builder.tsx) keeps edits in component state until the owner saves. This gives the owner room to change a type, replace its options and check the resulting layout before publishing any of those changes. Leaving the page loses unsaved work. The interface also provides an explicit way to discard the draft and load the latest saved version.

Visitors see disabled fields with an explanation that registration is closed. I wanted owners to be able to judge how a long description or a group of options reads on a phone without suggesting that someone could already join a waitlist.

## Architectural Decisions

I chose a relational row per question and a single document for the editing API. These choices address different concerns. A [question row](https://github.com/sthefanoc/waitlify/blob/ac02fe0ea4718811c9ea01402db8ab8451b241b2/apps/api/modules/questionnaires/models.py) has a UUID and belongs to exactly one campaign. The owner can move it without changing that identity. A request describes the desired final list, which makes a move, an insertion and a removal part of the same transaction.

The list is capped at 25 questions. That bound makes it practical to read and compare every row on each save. It also makes the cost of my straightforward implementation explicit. The service writes retained rows even when only one label changes. For a considerably larger editor I would measure the cost of those writes and consider updating only changed rows.

I kept options in a bounded JSON array. Their order matters and they currently have no independent lifecycle. A stored answer would change that trade-off. If an owner renamed the first option from “Morning” to “Evening”, storing the integer zero would silently change the apparent meaning of an old answer. Durable option identities and historical definitions need a design of their own before collection starts.

## Implementation

The [owner endpoint](https://github.com/sthefanoc/waitlify/blob/ac02fe0ea4718811c9ea01402db8ab8451b241b2/apps/api/modules/questionnaires/views.py) accepts GET and PUT. A GET returns the ordered questions and a revision. The [snapshot function](https://github.com/sthefanoc/waitlify/blob/ac02fe0ea4718811c9ea01402db8ab8451b241b2/apps/api/modules/questionnaires/services.py) computes that revision from the owner representation.

```python
def snapshot(rows):
    questions = OwnerQuestion(rows, many=True).data
    revision = hashlib.sha256(json.dumps(questions, sort_keys=True).encode()).hexdigest()
    return {"revision": revision, "questions": questions}
```

Sorting object keys makes their insertion order irrelevant. The array still preserves question order, and moving two rows changes the digest. This is a content comparison. If the stored representation returns to precisely the same state, a previous revision can match again.

The digest conveys no authority. Every write first finds the campaign through the signed-in account’s queryset, inside an atomic transaction.

```python
campaign = get_object_or_404(
    Campaign.objects.for_owner(request.user).select_for_update(), pk=pk
)
```

The campaign exists even when the list is empty. Locking only the questions would leave two simultaneous first saves with no shared row to lock. With the parent locked, the second writer waits and then compares its revision against the committed list. If the content changed, the endpoint returns HTTP 409 and the browser retains the local draft.

The replacement service builds a dictionary from the campaign’s current questions. Every supplied ID must consume one entry. An unknown ID and a repeated ID both fail the same check. New questions omit the ID, and any remaining entries are deleted. A change of kind replaces the question with a fresh UUID because the expected shape of an answer has changed.

The [serializers](https://github.com/sthefanoc/waitlify/blob/ac02fe0ea4718811c9ea01402db8ab8451b241b2/apps/api/modules/questionnaires/serializers.py) reject unknown fields and incompatible settings. For example, a boolean question cannot carry a text limit. Choice labels are trimmed and compared with Unicode case folding. The server requires actual JSON booleans for the required flag. The client resets options and limits when switching kinds so obsolete settings do not follow a question into its new form.

## Challenges and Solutions

Swapping positions zero and one exposes an awkward intermediate state. Writing the first row to position one briefly leaves two rows there. A conventional immediate unique constraint can reject that first update even though the final order is valid. PostgreSQL lets the transaction defer the check.

```python
models.UniqueConstraint(
    fields=["campaign", "position"],
    name="question_order",
    deferrable=models.Deferrable.DEFERRED,
),
```

Deferral solves the temporary collision. The service still owns the rule that positions are contiguous, assigning them from the array index. A database constraint on uniqueness alone would allow gaps.

A second issue appeared during review. Django can fetch the published campaign and its questions in separate queries. Between those reads the owner could revoke the link and start editing privately. The [public serializer](https://github.com/sthefanoc/waitlify/blob/ac02fe0ea4718811c9ea01402db8ab8451b241b2/apps/api/modules/campaigns/serializers.py) checks the active status, slug and publication key again in the question query. Even a previously loaded campaign instance cannot fetch newly private questions through a retired key.

## Testing and Validation

The [backend tests](https://github.com/sthefanoc/waitlify/blob/ac02fe0ea4718811c9ea01402db8ab8451b241b2/apps/api/modules/questionnaires/tests/test_questions.py) use two database connections and a barrier to submit the same starting revision. One request succeeded and the other received a conflict. Another test changes a label and then repeats an ID later in the same request. Reading the document afterwards verifies that the earlier write rolled back. A separate transaction test forces a duplicate position through the ORM and checks the failure at commit.

For the browser check I used two authenticated Chrome contexts and a third anonymous context. Each owner created a campaign and attempted to access the other owner’s questionnaire. Both foreign reads and writes returned 404. I exercised all five kinds, keyboard movement, saving, reloading, editing and publishing at 1280 and 375 pixels. The anonymous page showed five disabled groups and became unavailable after revocation. Neither width showed horizontal overflow in the tested flow.

The first browser script selected a disabled preview radio by its option label when it intended to edit a textbox. Targeting the textbox by role and accessible name made the distinction explicit. The [frontend tests](https://github.com/sthefanoc/waitlify/blob/ac02fe0ea4718811c9ea01402db8ab8451b241b2/apps/web/src/features/campaigns/pages.test.tsx) also check that visitor controls remain disabled.

## Lessons Learned

Ordering, concurrency and authorization each need a separate check. A valid final order says nothing about whether the editor saw the latest version. A matching revision says nothing about ownership. Keeping those checks distinct made it possible to exercise each failure independently and give a stale editor a useful recovery path.

## Next Steps

Lead registration will require decisions about consent, retention and deletion. Before accepting answers, I also need to preserve the exact definitions a visitor saw and enforce campaign agreement between a lead and each referenced question. Until those rules exist, the [shared renderer](https://github.com/sthefanoc/waitlify/blob/ac02fe0ea4718811c9ea01402db8ab8451b241b2/apps/web/src/features/campaigns/Questions.tsx) remains a preview.
