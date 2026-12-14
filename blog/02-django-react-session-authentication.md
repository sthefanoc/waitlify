---
title: "Session authentication for a Django and React single-page app"
description: "How Waitlify adds email identity, session login, CSRF protection and password reset to a Django REST Framework API consumed by a React client."
date: "2026-12-14"
tags:
  - Django
  - React
  - Security
  - Authentication
status: draft
---

# Session authentication for a Django and React single-page app

## Introduction

The first Waitlify milestone ended with one public endpoint and a plan: the next step would follow a browser through obtaining a CSRF token, submitting credentials, reading the current user and signing out. Milestone 02 builds that path, together with registration, profile edits, password changes and password reset by email.

A login form takes an afternoon. Deciding what the server should say about an unknown address, how a reset link is built and which requests must carry a CSRF token takes longer. This article walks through those decisions and reports what has been checked so far.

## What We Are Building

The API lives under `/api/auth/` and exposes eight endpoints:

- `GET csrf/` issues a CSRF token.
- `POST register/` creates an account.
- `POST login/` and `POST logout/` start and end a session.
- `GET` and `PATCH me/` read and update the signed-in user.
- `POST password/change/` changes the password of a signed-in user.
- `POST password/reset/` and `POST password/reset/confirm/` handle forgotten passwords.

The React client offers `/login`, `/register`, `/dashboard`, `/settings`, `/forgot-password` and `/reset-password/:uid/:token`, declared in [routes.tsx](https://github.com/sthefanoc/waitlify/blob/staging/apps/web/src/routes.tsx). Sign-in and registration are guest-only, and the dashboard and settings sit behind a `RequireAuth` guard. The full contract, including throttle rates and error shapes, is in the [authentication reference](https://github.com/sthefanoc/waitlify/blob/staging/docs/api/authentication.md).

The user model changes too. Milestone 01 extended `AbstractUser` and kept Django's username. Waitlify users sign in with an email address, so this milestone removes `username` and makes a canonical email the identifier.

## Architectural Decisions

The central choice was Django sessions over tokens. The browser and API share an origin: Vite proxies `/api/` in development, and production will need an equivalent reverse proxy. There, an `HttpOnly` session cookie is the simplest credential to protect, because page scripts cannot read it, and Django already handles rotation on login, invalidation on password change and server-side logout. A JWT in `localStorage` would trade those properties for statelessness Waitlify does not need. The price is CSRF: every cookie-authenticated unsafe request needs a token. The [decision record](https://github.com/sthefanoc/waitlify/blob/staging/docs/decisions/0002-session-authentication.md) lists the alternatives.

Second, I wrote the endpoints directly with DRF rather than adopting dj-rest-auth or django-allauth. Eight views on top of Django's `authenticate`, `login`, `PasswordResetForm` and `default_token_generator` are small enough to read in one sitting, and every behavior described here is visible in [views.py](https://github.com/sthefanoc/waitlify/blob/staging/apps/api/modules/accounts/views.py) and [services.py](https://github.com/sthefanoc/waitlify/blob/staging/apps/api/modules/accounts/services.py). The cost is that the project owns their maintenance.

Third, the API should not tell a stranger whether an address has an account. Registration always answers 202 with the same body. Login returns one error for an unknown email, a wrong password and an inactive account. A reset request always answers 202. When someone tries to register an existing address, the owner receives an email instead of the caller receiving an error.

## Implementation

**Canonical email identity.** One mailbox should map to one account, so [managers.py](https://github.com/sthefanoc/waitlify/blob/staging/apps/api/modules/accounts/managers.py) trims and lowercases the whole address, not only the domain:

```python
return (value or "").strip().lower()
```

The manager applies the same function in `get_by_natural_key`, which makes login case-insensitive while storage stays canonical. Application code is not the only guard. [Migration 0002](https://github.com/sthefanoc/waitlify/blob/staging/apps/api/modules/accounts/migrations/0002_canonicalize_user_emails.py) canonicalizes existing rows and aborts if two rows collapse into one address, listing only user UUIDs in the error. [Migration 0003](https://github.com/sthefanoc/waitlify/blob/staging/apps/api/modules/accounts/migrations/0003_email_identity.py) drops `username`, makes `email` unique and adds check constraints. The canonical-form check in [models.py](https://github.com/sthefanoc/waitlify/blob/staging/apps/api/modules/accounts/models.py) reads:

```python
models.CheckConstraint(
    condition=models.Q(email=Lower(Trim("email"))),
    name="accounts_user_email_lowercase",
),
```

The database therefore rejects an uppercase or space-padded value even when a code path bypasses `save()`.

**CSRF for anonymous callers.** DRF's `SessionAuthentication` enforces CSRF only after a user is authenticated. That leaves register, login and password reset open to cross-site posts, including login CSRF, where an attacker signs a victim into the attacker's account. Every auth view therefore runs Django's check explicitly:

```python
def enforce_csrf(request: Request) -> None:
    """Run Django's CSRF check regardless of authentication state.

    The response never reflects Django's failure reason, which can echo request headers
    such as ``Origin`` or ``Referer`` back to the caller.
    """
    check = CSRFCheck(lambda _request: None)
    check.process_request(request)
    if check.process_view(request, None, (), {}):
        raise PermissionDenied(CSRF_FAILED)
```

`CSRF_FAILED` is a fixed string, `"CSRF Failed: Fetch a token from /api/auth/csrf/ and retry."`. The `CSRF Failed:` prefix lets the client tell a CSRF rejection apart from a missing session, since both return 403. A shared base class, `CsrfEnforcedAPIView`, calls `enforce_csrf` from `perform_authentication`, so the check runs before authentication, permissions and throttles.

`GET csrf/` sets the `csrftoken` cookie and returns a masked token derived from the same secret. Django re-masks the value on every call, so the body never matches the cookie byte for byte, yet either is accepted in `X-CSRFToken`. On the client, [api.ts](https://github.com/sthefanoc/waitlify/blob/staging/apps/web/src/lib/api.ts) requests a fresh token before every unsafe request, because login rotates it:

```ts
if (!SAFE_METHODS.has(method)) {
  headers['X-CSRFToken'] = await fetchCsrfToken(options.signal);
}
```

That costs one extra GET per mutation and removes a class of stale-token bugs.

**Registration without enumeration.** `register_user` lets the database decide whether the address exists:

```python
try:
    with transaction.atomic():
        user = User.objects.create_user(
            email=email, password=password, first_name=first_name, last_name=last_name
        )
except IntegrityError:
```

`create_user` hashes the password before the insert, so both branches pay for hashing. Two concurrent registrations for the same address cannot produce two accounts, because the unique constraint settles the race and the loser takes the existing-account branch.

**Throttling.** Registration, login and the reset endpoints each have a per-IP scope. Login and reset requests add an [EmailRateThrottle](https://github.com/sthefanoc/waitlify/blob/staging/apps/api/modules/accounts/throttles.py) keyed on the submitted address, so one account cannot be targeted from many IPs. The cache key holds a digest, never the address:

```python
digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
```

`NUM_PROXIES` defaults to 0, so the client IP comes from `REMOTE_ADDR`. Leaving it unset would let callers rotate `X-Forwarded-For` to escape per-IP limits.

**Reset links and redirects.** Reset emails link to `{DJANGO_FRONTEND_URL}/reset-password/:uid/:token`, built from a setting rather than the attacker-influenced `Host` header. Tokens come from Django's generator, expire after one hour by default and stop validating once the password hash changes. After sign-in the client honors a return path, a classic open-redirect vector, so [redirect.ts](https://github.com/sthefanoc/waitlify/blob/staging/apps/web/src/lib/redirect.ts) accepts only in-app paths and rejects `//host` values, backslashes, control characters and auth pages.

## Challenges and Solutions

The CSRF gap was the first surprise. DRF documents the behavior, but it is easy to assume that `SessionAuthentication` protects every endpoint. Making the check explicit on a base class removed the reliance on memory. A related detail: Django's failure reason can include the rejected `Origin` or `Referer` value, so echoing it would reflect attacker-chosen input. The response now carries one generic message, and a test confirms that a hostile `Origin` never appears in the body.

The second came from the database constraint. An early version compared `email` with `Lower(email)`. That rejected uppercase letters but accepted leading or trailing spaces, which `canonicalize_email` strips. Python and SQL disagreed about what canonical meant. The constraint now compares against `Lower(Trim("email"))`, so the database encodes the same rule as the application. SQL `TRIM` strips spaces only, so the Python function remains the stricter of the two.

The third was a race in password reset. An early confirm path validated the token and then saved the new hash, so two concurrent submissions of one link could both pass validation before either save invalidated the token. `reset_password` now runs inside `transaction.atomic()` and loads the user with `select_for_update()` before touching the token:

```python
if not default_token_generator.check_token(user, token):
    raise InvalidPasswordResetLink
validate_password(new_password, user=user)
set_user_password(user, new_password)
```

A second request with the same link waits for the row lock, then reads the new hash, and the token no longer validates.

Finally, email delivery must not change the API response. `_deliver` catches every exception and logs only the user's UUID and the exception class, so an SMTP outage cannot turn a generic 202 into a revealing 500. Tests in [test_registration.py](https://github.com/sthefanoc/waitlify/blob/staging/apps/api/modules/accounts/tests/test_registration.py) force a delivery error whose text contains the recipient address and assert that the log line omits it.

## Testing and Validation

These checks passed against the backend:

- `python manage.py check` reported no issues.
- `python manage.py makemigrations --check --dry-run` reported no model drift.
- `python manage.py spectacular --validate --fail-on-warn` validated the OpenAPI schema without warnings.

On the frontend, `npm ci` installed the locked dependencies and `npm run build` completed.

I also drove the full flow in Chrome through Playwright against the local stack: sign up, sign in, reload the page and stay signed in, edit the profile, change the password, sign out, request a password reset, open the link from the file-based email backend in a temporary directory, set a new password and sign in again with it. The settings page was then checked at a 375-pixel viewport width and showed no horizontal overflow. Every step behaved as expected.

The browser run confirms that session restoration on reload, authenticated profile changes and the reset link format work end to end. All 151 backend tests and 119 frontend tests passed. PostgreSQL tests exercised conflicting registrations and simultaneous reset attempts. The [milestone checklist](https://github.com/sthefanoc/waitlify/blob/staging/docs/milestones/02-authentication.md) records the remaining manual checks.

## Lessons Learned

Most authentication work happens off the happy path. What a failed login reveals, where a reset link points and which requests carry a CSRF token matter more than the form itself.

A rule enforced in two places needs one definition. The `Lower` versus `Lower(Trim)` gap was small, but it showed how a database constraint and an application function can drift apart while both look correct in isolation.

Uniform responses need uniform side effects. A generic 202 helps little if one branch fails differently. Hashing in both branches and absorbing delivery errors keep the response shape consistent, although synchronous email sending can still create timing differences.

## Next Steps

Before production, throttles need a shared cache instead of per-process memory, email delivery should move to a background queue, and registration should verify mailbox ownership. The frontend still needs a dedicated pass with keyboard navigation and a screen reader to confirm form errors are announced.

When campaigns arrive, every query will need to be scoped to the authenticated owner, and the session boundary built here is what those checks will rely on.
