---
title: "Building a Django lead dashboard that preserves historical answers"
description: "How Waitlify scopes PostgreSQL queries by owner, exports filtered CSV and reports on changing questionnaires from React."
date: "2026-12-14"
tags:
  - Django
  - PostgreSQL
  - React
  - Software Engineering
status: draft
---

# Building a Django lead dashboard that preserves historical answers

## Introduction

Imagine a campaign that asks which workshop someone wants to attend. On Monday the choices are morning and afternoon. On Wednesday the organizer switches to beginner and advanced. A week later they remove the question. What should the organizer see when opening Monday’s registrations?

That example makes a surprisingly good test for a reporting system. An answer needs its original context in three places. The organizer needs to read it, select the people who gave it and understand how many people picked each option. A spreadsheet handed to a colleague should preserve that context too.

Waitlify already stored a copy of each answered question at registration time. In this milestone I used those copies to build a reporting workflow, starting with the limits of what they can tell us.

## What We Are Building

The [React campaign panel][panel] opens on demand. It shows retained registrations, capacity use and counts for days with activity. A separate table lets the organizer search names and addresses, set a date range and restrict results to a saved question or option. Selecting a name expands the original answers under that row.

The distinction between the campaign and the current search matters. If an organizer filters a full campaign down to three morning attendees, the capacity indicator should still show a full campaign. The export, on the other hand, should contain those three attendees even if they span several pages.

## Architectural Decisions

I started with the [registration service][register]. It enumerates the questionnaire in order and writes an answer only when the visitor provides one. That means the database can establish that someone answered a question. A missing row leaves several possibilities open. The question may have been optional, or the organizer may have added it after the registration.

I chose to report answer counts for each distinct saved definition. PostgreSQL groups the JSON objects, so changes to position, wording, options and validation settings can separate two groups even when their question IDs match. Reverting to the identical definition combines the groups again. This is useful for comparing responses under the same conditions, although it cannot reconstruct a chronological edit log.

For a multiple-choice question, someone who selects two workshops adds one to the respondent count and one to each workshop. For a boolean question, false is a recorded response. For prose, the report counts submissions without returning private text. The platform has no visitor denominator, so there is no conversion percentage.

I also chose to derive reports from the rows that remain in PostgreSQL. A removal changes historical totals. That is the intended meaning of the word “retained” in the interface. Maintaining a separate lifetime counter would introduce another decision about what should survive a removal.

## Implementation

The [Django views][views] resolve the campaign through the signed-in owner. A detail request then looks up its lead within that campaign. This second restriction matters even when the caller owns the campaign in the URL. Otherwise a valid campaign could become a route to an unrelated lead.

Search and export both accept JSON through authenticated POST requests. Keeping names and addresses out of query strings reduces their appearance in access logs and browser history. The client fetches a fresh CSRF token and the views disable caching. Operators still need to keep request bodies and database parameters out of diagnostics.

Both endpoints call the same [query function][reporting]. Its final lines provide a consistent order when several registrations have identical timestamps.

```python
    sort = filters["sort"]
    return rows.order_by(sort, "-id" if sort.startswith("-") else "id")
```

That tie-breaker makes repeated reads predictable on unchanged data. New arrivals can still shift offset pages. Export avoids walking pages and reads the entire filtered selection through a database iterator.

The table omits answers. Detail and CSV need them, and a loop that queries each registration separately would make database round trips grow with the number of rows. I used a correlated PostgreSQL array subquery instead.

```python
def with_history(rows):
    history = (
        Answer.objects.filter(lead=OuterRef("pk"))
        .order_by("definition__position")
        .values(item=JSONObject(definition="definition", value="value"))
    )
    return rows.annotate(history=ArraySubquery(history))
```

The database still performs work for each lead. The existing unique index beginning with lead ID supports those lookups. This approach keeps the outer result at one row per registration and preserves saved question order even when optional fields leave gaps.

## Challenges and Solutions

A column per question sounds convenient until a label is reused. A column per version can produce an exceptionally wide spreadsheet. I chose five stable columns and encoded the ordered history as JSON in the last one. This keeps booleans, lists and descriptions intact. It also means someone building a pivot table needs to unpack the JSON first.

Quoting CSV handles separators and embedded quotes. Spreadsheet applications can still interpret a name beginning with an equals sign as a formula. The writer prefixes risky names and addresses with an apostrophe. The JSON cell begins with an array delimiter. Anyone flattening it later needs to protect the extracted values again.

Another issue appeared during review. The form held pending edits while the table displayed the last applied query. An organizer narrowing a search could have exported more people than intended. The panel now removes the download action as soon as an input changes and explains how to restore it.

## Testing and Validation

One of my first tests assumed that an email beginning with a plus sign would precede one beginning with a digit. Local PostgreSQL sorted them differently. I changed the test to compare the returned page with the database’s email ordering. A separate test checks UUID ordering across two pages of tied timestamps.

The [backend tests][tests] also count database queries with authentication supplied by the test client. Exporting 222 registrations took two statements including campaign resolution. The analytics test used three. These assertions detect additional round trips, while leaving execution cost as a separate question.

I ran EXPLAIN on temporary tables with 20,000 synthetic rows. With ten evenly represented campaigns, PostgreSQL chose a backward time index scan and incremental sort for the latest twenty registrations. With 200 campaigns it chose the composite campaign, time and UUID index. The substring count plan filtered email after narrowing by campaign. Those observations explain why I kept the timeline index and deferred additional text indexes pending representative workloads.

Locally, 246 backend tests and 148 frontend tests passed. I also drove Chrome at 1280 and 375 pixels with separate owner sessions. Anonymous visitors registered across two questionnaire versions per campaign. I removed the questions, opened the earlier answers and parsed both filtered downloads. Each contained the original options and one protected name. Both owners received 404 responses when attempting the other campaign’s reports.

## Lessons Learned

A useful reporting contract starts with what the write path actually records. The absence of unanswered snapshots influenced filtering, chart labels and the decision to omit rates. Privacy also affected the interface. A small distinction between pending and applied filters changed which personal records could leave the browser.

## Next Steps

The roadmap moves next to background email workflows. Before introducing a queued task, I would check how it should behave when a registration disappears between scheduling and execution. The dashboard can read current rows on demand. A delayed operation needs to reconsider eligibility at the moment it runs.

[panel]: https://github.com/sthefanoc/waitlify/blob/34b8ac32e25680030a226e780d708f1117338903/apps/web/src/features/campaigns/Leads.tsx
[register]: https://github.com/sthefanoc/waitlify/blob/34b8ac32e25680030a226e780d708f1117338903/apps/api/modules/leads/services.py
[views]: https://github.com/sthefanoc/waitlify/blob/34b8ac32e25680030a226e780d708f1117338903/apps/api/modules/leads/dashboard.py
[reporting]: https://github.com/sthefanoc/waitlify/blob/34b8ac32e25680030a226e780d708f1117338903/apps/api/modules/leads/reporting.py
[tests]: https://github.com/sthefanoc/waitlify/blob/34b8ac32e25680030a226e780d708f1117338903/apps/api/modules/leads/tests/test_dashboard.py
