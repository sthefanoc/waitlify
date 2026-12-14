---
title: "Keeping Django campaigns private in a shared PostgreSQL database"
description: "How Waitlify scopes campaign queries, handles concurrent slug claims and tests tenant isolation through Django REST Framework and React."
date: "2026-12-14"
tags:
  - Django
  - PostgreSQL
  - React
  - Software Engineering
status: draft
---

# Keeping Django campaigns private in a shared PostgreSQL database

## Introduction

Imagine opening a dashboard with one campaign and seeing a pagination link to a second page. You follow the link and find an empty list. Nothing on the screen identifies another customer, yet the application has already told you something about their data.

That example shaped how I built campaign management for Waitlify. An authenticated session tells Django who made the request. The next question is which rows that person can count, search, open and change. Answering it separately in each endpoint makes it easy to protect the obvious detail page and overlook the count at the top of the list.

## What We Are Building

An account holder can create a private campaign, choose a slug, describe the project and record an optional launch date. The dashboard supports search, status filters and pagination. A campaign begins as a draft. Its owner can activate it, pause it, archive it or restore an archived campaign to draft.

All of this happens behind the existing Django session and React route guard. Activation records the owner’s decision about the campaign’s lifecycle. Nothing becomes publicly accessible. That distinction lets us test the private management API before designing a separate contract for visitors.

## Architectural Decisions

I chose a shared database and a shared campaign table. Each campaign belongs to exactly one account through a required foreign key to Django’s configured user model. The [model and queryset](https://github.com/sthefanoc/waitlify/blob/19f5f7d2fbbc94a5bf5242bb585919e5201825e8/apps/api/modules/campaigns/models.py) put the ownership predicate in one place.

```python
class CampaignQuerySet(models.QuerySet):
    def for_owner(self, user):
        return self.filter(owner=user) if user.is_authenticated else self.none()
```

Django querysets are lazy. The view can add a search condition and ordering before PostgreSQL executes the query. DRF can count that same restricted set for pagination. A detail request applies a UUID lookup to it. If the requested row belongs to another account, the lookup has the same outcome as a request for an unknown UUID.

This is application-level isolation. Direct ORM access still has the power to read every campaign. PostgreSQL row-level security could add a second enforcement layer, but it would require a reliable way to set and clear tenant context on database connections. For now, every new campaign query deserves an explicit ownership check in review.

A separate decision concerns the namespace. A globally unique slug reserves a possible future address without requiring an account prefix. The cost is that a caller can discover whether a particular slug is available, including one reserved by a draft. The API returns a generic conflict message and withholds the owner and campaign details. Products where even the existence of a project is sensitive should consider owner-local identifiers until publication.

## Implementation

The [collection and detail views](https://github.com/sthefanoc/waitlify/blob/19f5f7d2fbbc94a5bf5242bb585919e5201825e8/apps/api/modules/campaigns/views.py) share a queryset implementation. Schema generation has no signed-in customer, so it receives an empty queryset that still carries model metadata.

```python
def get_queryset(self):
    if getattr(self, "swagger_fake_view", False):
        return Campaign.objects.none()
    return Campaign.objects.for_owner(self.request.user)
```

Creation needs a different safeguard because there is no existing row to filter. The collection view supplies the owner when saving a validated request.

```python
def perform_create(self, serializer):
    self.save_campaign(serializer, owner=self.request.user)
```

The [serializer](https://github.com/sthefanoc/waitlify/blob/19f5f7d2fbbc94a5bf5242bb585919e5201825e8/apps/api/modules/campaigns/serializers.py) rejects unexpected keys. This catches attempts to send an owner ID alongside ordinary changes and also helps a developer spot a misspelled field. The API exposes a UUID and timestamps for reading without allowing the client to assign them.

I kept status changes on the same PATCH endpoint as other edits. A transition table defines the valid next states. The response includes those choices, so the [React detail view](https://github.com/sthefanoc/waitlify/blob/19f5f7d2fbbc94a5bf5242bb585919e5201825e8/apps/web/src/features/campaigns/pages.tsx) can map each target to an action label. A paused campaign offers activation and archiving. Restoring an archived campaign sends it back through draft, giving the owner a chance to review it.

## Challenges and Solutions

Two requests can both observe that a slug is free. Checking availability in Python before inserting would still leave a gap between the check and the write. I used a database uniqueness constraint and handled the conflict around an atomic block. PostgreSQL resolves the competing claims. The caller that loses receives a field error that the form can display while preserving the rest of the input.

Status changes have a different race. Consider two tabs showing an active campaign. One archives it while the other sends a pause request. Accepting both actions based on the original state would allow a transition from archived to paused. The detail view uses `select_for_update()` inside a transaction for PATCH and DELETE. Validation runs after the row is locked, so a waiting request sees the committed state before deciding whether it can proceed. This still permits a later edit to overwrite an earlier description. Detecting stale text edits would require a version check.

A smaller integration issue surfaced when I inspected the generated OpenAPI document. The schema passed validation, yet the write operations initially described CSRF only in an error response. I added an explicit required header parameter to each write. A syntactically valid schema can still leave a client developer guessing how to make a successful request.

## Testing and Validation

The [backend tests](https://github.com/sthefanoc/waitlify/blob/19f5f7d2fbbc94a5bf5242bb585919e5201825e8/apps/api/modules/campaigns/tests/test_campaigns.py) exercise constraints directly and through the API. A transaction test uses two accounts, two database connections and a barrier to start competing requests for the same slug. The test observed one successful creation, one validation error and one stored campaign.

I also ran the application through Vite and Django with two independent Chrome contexts. One viewport was 1280 pixels wide and the other was 375. Each account created a campaign through the dashboard. I used each context’s authenticated request client to try reading, editing and deleting the other campaign. All six attempts returned 404. Each account saw one campaign and searching for the other slug returned zero results.

Both owners could then edit their own campaign, move it through the lifecycle and confirm deletion. Across the repository, 169 backend tests and 128 frontend tests passed. The [React tests](https://github.com/sthefanoc/waitlify/blob/19f5f7d2fbbc94a5bf5242bb585919e5201825e8/apps/web/src/features/campaigns/pages.test.tsx) cover details that the successful browser flow skips, including cancelling deletion and preserving a rejected slug edit.

## Lessons Learned

The most useful isolation assertion was the count of one. It tested the boundary before the browser rendered a single campaign card. Comparing that count with the result of a targeted search gave me confidence that both unfiltered and filtered requests started from the same authorized rows.

The concurrency tests also clarified the division of responsibility. A unique index decides which transaction gets a slug. A locked read gives application code the current status it needs to evaluate a transition. Each mechanism addresses a different failure mode.

## Next Steps

The next design question is what a visitor should learn from a campaign URL. A public page will need explicit publication rules and a narrow set of visible fields. Before linking to those pages, I would revisit what happens to an old address when an owner changes a slug or permanently deletes a campaign. Today that address becomes available immediately. Once people share links, reuse carries a different risk.
