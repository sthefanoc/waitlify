# 02 — Authentication and user management

Implemented and locally validated on 2026-12-14. Owner review pending.

## Scope

Email-identified accounts with Django session authentication for the React client: registration, sign-in, sign-out, current user, profile name edits, password change and password reset by email. See the [API reference](../api/authentication.md) and [decision 0002](../decisions/0002-session-authentication.md).

## Implementation

- [x] Check constraint compares `email` with `LOWER(TRIM(email))`, with a migration, so the database matches `canonicalize_email`.
- [x] Password reset confirmation validates the token and updates the password in one transaction with a row lock.
- [x] Frontend pages `/login`, `/register`, `/dashboard`, `/settings`, `/forgot-password` and `/reset-password/:uid/:token`, with an authenticated route guard and safe post-login redirects.
- [x] `DJANGO_FRONTEND_URL` default set to `http://127.0.0.1:5173`.

## Backend acceptance checks

- [x] Migrations 0002 and 0003 apply on a fresh database and on one with mixed-case and username-only users. Collisions and unusable addresses abort without changes and report UUIDs only.
- [x] PostgreSQL rejects uppercase, padded and blank emails and duplicate canonical emails through constraints, not only through `save()`.
- [x] Every `POST` and `PATCH` under `/api/auth/` returns 403 without a valid CSRF token, for anonymous and signed-in callers.
- [x] Registration returns an identical 202 body for new and existing addresses, sends the matching email and never signs the caller in. Concurrent duplicate registrations create one account.
- [x] Login returns one error for unknown email, wrong password and inactive account, rotates the session key and CSRF token, and accepts any email casing.
- [x] Logout ends the session and returns 204 for anonymous callers.
- [x] `GET me/` returns 403 without a session. `PATCH me/` updates names only and rejects other keys.
- [x] Password change rejects a wrong current password, keeps the current session and invalidates another session for the same user.
- [x] Password reset returns an identical 202 for unknown, inactive and active addresses, emails only eligible users, and builds links from `DJANGO_FRONTEND_URL` regardless of the request `Host`.
- [x] Reset confirmation rejects invalid, expired and reused links with one error, invalidates all sessions and does not sign in. Two concurrent confirmations of one link cannot both succeed.
- [x] Each throttle scope returns 429 at its documented rate. Email throttles key on a digest. `X-Forwarded-For` does not change the client IP when `DJANGO_NUM_PROXIES` is 0.
- [x] One signed-in user cannot read or change another user's data through any auth endpoint.
- [x] Logs from failed email delivery contain the user UUID and exception class only.

## Frontend acceptance checks

- [x] Each unsafe request fetches a fresh CSRF token and sends it in `X-CSRFToken`.
- [x] Registration and reset request pages show the server's generic acknowledgement.
- [x] Signed-out visitors to `/dashboard` and `/settings` are sent to `/login` and return to the original page after sign-in. Unsafe return paths fall back to `/dashboard`.
- [x] Field and non-field errors from the API appear next to the related inputs with accessible alert markup.
- [x] A reset link from a temporary file mailbox opens `/reset-password/:uid/:token` and completes the flow.

## README checks

- [x] Ruff lint and formatting.
- [x] `python manage.py check`.
- [x] `python manage.py makemigrations --check --dry-run` reports no drift.
- [x] `python manage.py migrate --noinput` on PostgreSQL.
- [x] `python manage.py spectacular --validate --fail-on-warn`.
- [x] 151 pytest tests passed on PostgreSQL.
- [x] Clean `npm ci`, Prettier, ESLint, strict TypeScript, 119 Vitest tests and production build.
- [x] [Hosted API and web jobs](https://github.com/sthefanoc/waitlify/actions/runs/49358760253) passed.
- [ ] Manual browser checks of every route, keyboard navigation and screen reader announcements.

## Documentation

- [x] README, architecture overview, data model ERD, decision 0002, API reference and draft article written. Owner review pending.
- [x] Article testing section updated with observed results.

Playwright drove Chrome through registration, login, reload, profile and password changes, logout, file-based recovery and a second login. Settings fit a 375px viewport. Direct and proxied health requests returned HTTP 200.
