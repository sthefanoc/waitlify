---
title: "Publishing a Django campaign without exposing its management API"
description: "How Waitlify uses explicit publication, revocable links and a shared React preview to separate public pages from private campaigns."
date: "2026-12-14"
tags:
  - Django
  - React
  - PostgreSQL
  - Software Engineering
status: draft
---

# Publishing a Django campaign without exposing its management API

## Introduction

Imagine a founder sharing a launch announcement, then deleting the project a few months later. Another team claims the same slug. What should happen when a reader follows the original announcement?

Waitlify already had an answer for the database. A campaign slug was globally unique while the campaign existed, and deletion released it. Introducing public links made that rule visible outside the application. A perfectly valid database operation could send readers of an old announcement to a completely different team.

Milestone 04 gave me a chance to address that problem before anyone depended on the URL format. It also raised a second question. What had existing owners actually agreed to publish when they activated a campaign in a private dashboard?

## What We Are Building

An owner can open a campaign, edit its brand and headline, add supporting copy, choose a palette and alignment, and preview a launch countdown. The preview responds to keystrokes without sending a request for each edit. The owner can save changes while the campaign is private, activate it, then explicitly publish the page.

A visitor following the shared link sees the published design. The main button copies the page URL. An owner can customize its label while the application determines its behavior. This gives visitors a useful action before lead registration exists. The page collects no names, email addresses or payments.

## Architectural Decisions

I kept the design on the [campaign model](https://github.com/sthefanoc/waitlify/blob/e81d763c537124dcf08b885e1e2fb278c05941bb/apps/api/modules/campaigns/models.py). Each campaign has one presentation and the same owner controls both. A separate table would introduce another object whose creation, deletion and authorization would need coordinating. A JSON document would make adding arbitrary keys easy, but the editor currently offers a small, stable set of options.

Typed columns let Django describe string limits and choices. PostgreSQL checks the theme, required copy and a particularly important invariant.

```python
models.CheckConstraint(
    condition=models.Q(public_key__isnull=True) | models.Q(status=Status.ACTIVE),
    name="only_active_public",
),
```

This expression permits an active campaign with no publication key. That case matters during the upgrade. The [migration](https://github.com/sthefanoc/waitlify/blob/e81d763c537124dcf08b885e1e2fb278c05941bb/apps/api/modules/campaigns/migrations/0002_public_pages.py) leaves the key null on every existing campaign. An owner who activated a private project last week can review the public copy before anyone sees it.

A second design choice was to give each publication its own random UUID. A public address contains a readable slug and this additional segment. The campaign's internal primary key stays in the management interface. The trade-off is a longer URL, which is one reason both the dashboard and visitor page offer clipboard controls.

## Implementation

The existing owner endpoint already scoped queries to the signed-in account and held a row lock during updates. I reused that transaction so a single PATCH can update the headline and publish the result. The serializer validates the requested transition, removes the write-only publication instruction and passes the proposed changes to the model.

```python
def publication_key(self, changes, publish):
    if changes.get("status", self.status) != Status.ACTIVE or publish is False:
        return None
    if (publish and not self.public_key) or (
        self.public_key and changes.get("slug", self.slug) != self.slug
    ):
        return uuid.uuid4()
    return self.public_key
```

The distinction between omission and false is important. An ordinary edit preserves the link. Explicit revocation clears it. Changing the normalized slug during publication generates a fresh key, so even changing the slug back cannot resurrect an older address. Pausing or archiving also clears the key. Reactivation requires a separate decision to share again.

The public [read view](https://github.com/sthefanoc/waitlify/blob/e81d763c537124dcf08b885e1e2fb278c05941bb/apps/api/modules/campaigns/views.py) disables authentication, permits anonymous access and filters by active status and slug. DRF then applies the publication key lookup. A visitor signed in to another account receives the same representation as an anonymous reader.

The [public serializer](https://github.com/sthefanoc/waitlify/blob/e81d763c537124dcf08b885e1e2fb278c05941bb/apps/api/modules/campaigns/serializers.py) has a short field list. Even the optional launch date passes through an explicit disclosure rule.

```python
def get_launch_date(self, obj) -> date | None:
    """Midnight UTC on this date. Hidden or unscheduled dates return null."""
    return obj.launch_date if obj.show_countdown else None
```

Hiding the timer with CSS alone would leave the date readable in the network response. Returning null also makes hidden and unscheduled dates look identical to the visitor.

On the client, the [public route](https://github.com/sthefanoc/waitlify/blob/e81d763c537124dcf08b885e1e2fb278c05941bb/apps/web/src/routes.tsx) sits beside the layout that restores the dashboard session. Its fetch omits credentials. The [renderer](https://github.com/sthefanoc/waitlify/blob/e81d763c537124dcf08b885e1e2fb278c05941bb/apps/web/src/features/campaigns/PublicPage.tsx) uses the same theme map and typography in the dashboard and on the public page. Container queries adapt the type size to the space available inside the preview, even when the browser itself is wide.

## Challenges and Solutions

The campaign already stored a calendar date. A countdown needs an instant. Interpreting midnight locally would show different remaining times to people in different time zones. I chose midnight UTC and displayed that convention beside the date. The timer computes remaining seconds from the clock on each tick. After a background tab resumes, the next tick catches up automatically. Reaching the date changes the message and leaves publication alone.

Another issue was the distinction between saving a design and showing a preview. An editor can display trailing spaces that disappear during server validation. During review I changed the editor to apply the returned fields after a successful save. On validation failure it retains the owner's draft. This makes the saved preview reflect what a new visitor will receive.

The design also limits what a campaign can ask the browser to execute. Text renders as React children. The server rejects angle brackets in page copy and only accepts named themes. The application supplies the CSS classes and constructs clipboard URLs from the current origin and validated route segments. There is no owner-supplied HTML, stylesheet or link destination.

## Testing and Validation

The [backend tests](https://github.com/sthefanoc/waitlify/blob/e81d763c537124dcf08b885e1e2fb278c05941bb/apps/api/modules/campaigns/tests/test_campaigns.py) compare the entire anonymous response with an expected dictionary. If a later change adds a private field, the equality assertion fails. Other cases exercise database constraints directly, attempt changes as another owner, rename a campaign twice and reuse a deleted slug under a different account.

I ran the PostgreSQL suite and the [frontend tests](https://github.com/sthefanoc/waitlify/blob/e81d763c537124dcf08b885e1e2fb278c05941bb/apps/web/src/features/campaigns/pages.test.tsx). The suites passed with 188 and 135 tests respectively. The route tests check credential omission, unavailable pages, timer states, publication payloads and validation feedback.

I also drove Chrome with Playwright using two authenticated contexts and an anonymous visitor. The owner flows ran at 1280×800 and 375×800. I checked horizontal fit, reloaded saved designs, copied links and followed them after revocation. The visitor made no authentication requests. These checks still leave hands-on screen reader testing for a separate review.

## Lessons Learned

Publication has a lifetime of its own. A slug can remain reserved while a page is private, and a campaign can remain active after an owner withdraws its page. Modeling those cases explicitly made the migration and revocation rules easier to test.

There is also a practical limit to revocation. A new request can fail immediately while an already open tab continues displaying the content it received. Cache controls help with subsequent reads. Owners should treat anything they publish as copyable.

## Next Steps

The next planned milestone is a questionnaire builder. Its design will need to distinguish owner editing data from the questions eventually shown to visitors. The public response tests in this milestone provide a useful starting point for reviewing that boundary before collecting any answers.
