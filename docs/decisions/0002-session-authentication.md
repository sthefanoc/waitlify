# 0002 — Email identity and Django session authentication

## Context

Creators need accounts before they can own campaigns. The React client and the Django API share one origin through the Vite proxy in development, and production is expected to route `/api/` through an equivalent reverse proxy. Milestone 01 used Django's username field and denied unauthenticated API access by default. Account flows must not reveal which email addresses are registered, and credentials must not be readable by page scripts.

## Decision

Identify users by a canonical email address. Trim and lowercase the whole address in application code and enforce the same rule, uniqueness and non-blankness with database constraints. Remove `username` through a two-step data then schema migration that aborts on collisions.

Authenticate the browser with Django sessions stored in PostgreSQL. The session cookie is `HttpOnly` and `SameSite=Lax`, and `Secure` outside local HTTP development. Enforce Django's CSRF check on every unsafe auth request, including anonymous ones, through a shared `CsrfEnforcedAPIView` base class. The client fetches a fresh token from `GET /api/auth/csrf/` before each unsafe request.

Implement the eight endpoints under `/api/auth/` directly with DRF on top of Django's `authenticate`, `login`, `logout`, `update_session_auth_hash`, `PasswordResetForm` and `default_token_generator`. Keep business rules in `services.py`.

Resist account enumeration. Registration and reset requests always return 202 with a fixed body. Login returns one error for unknown email, wrong password and inactive accounts. An attempt to register an existing address emails the owner instead of returning an error.

Throttle per client IP on every public endpoint and additionally per email digest on login and reset requests. Build email links from the `DJANGO_FRONTEND_URL` setting, never from the request `Host`.

## Alternatives

JWTs in `localStorage` are readable by any injected script and need custom revocation. JWTs in cookies still need CSRF protection and add refresh token rotation without a benefit for a same-origin client. DRF `TokenAuthentication` stores long-lived bearer tokens that the browser must hold in script-accessible storage. dj-rest-auth or django-allauth would provide these flows and social login, but bring configuration surface and default behaviors, such as distinct errors for existing accounts, that would need overriding; the required flows are small enough to own. An external identity provider would move password storage out of the project at the cost of a vendor dependency and a more complex local setup. Lowercasing only the domain part of an email follows RFC 5321 but allows two accounts for one mailbox on providers that treat the local part case-insensitively, as most mainstream providers do.

## Consequences

Sessions can be revoked server-side, password changes invalidate other sessions and login rotates both the session key and the CSRF token. Every mutation costs one extra CSRF request. The API depends on same-origin routing; a client on another origin would need `CSRF_TRUSTED_ORIGINS`, `SameSite=None` cookies and CORS, which this decision does not cover. Native mobile clients would need a different scheme.

Enumeration resistance is response-level. Synchronous email sending can still create measurable timing differences, and registration currently activates accounts without verifying mailbox ownership. Throttle counters use the default per-process memory cache, so limits are per worker and reset on restart until a shared cache is configured. `DJANGO_NUM_PROXIES` must match the deployment, or throttles either trust spoofed `X-Forwarded-For` values or limit the proxy instead of clients.

Owning the endpoints means owning their maintenance and tests. Revisit this decision when social login, multi-factor authentication or a non-browser client becomes a requirement.
