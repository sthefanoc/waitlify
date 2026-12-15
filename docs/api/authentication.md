# Authentication API

All endpoints live under `/api/auth/`, are tagged `auth` in the [OpenAPI schema](http://127.0.0.1:8001/api/schema/) and are implemented in [views.py](../../apps/api/modules/accounts/views.py). The React client calls them through [api.ts](../../apps/web/src/lib/api.ts) and [auth-api.ts](../../apps/web/src/lib/auth-api.ts).

## Conventions

- **Transport.** JSON request and response bodies. Send `Content-Type: application/json` on requests with a body.
- **Session.** Authentication uses the Django session cookie `sessionid`. It is `HttpOnly`, `SameSite=Lax` and `Secure` when `DJANGO_SECURE_COOKIES` is true (the default whenever `DJANGO_DEBUG` is false).
- **CSRF.** Every `POST` and `PATCH` must send `X-CSRFToken` with the value returned by `GET /api/auth/csrf/`, whether or not the caller is signed in. Over HTTPS Django also validates the `Origin` or `Referer` header against the host and `DJANGO_CSRF_TRUSTED_ORIGINS`.
- **Unauthenticated callers** receive `403`, not `401`, because session authentication sends no `WWW-Authenticate` challenge. Clients distinguish this from a CSRF failure by the `detail` prefix `CSRF Failed:`.
- **CSRF failures** always return the same body, `{"detail": "CSRF Failed: Fetch a token from /api/auth/csrf/ and retry."}`. Django's specific reason is never reflected, because it can echo request headers such as `Origin` or `Referer`.
- **Order of checks.** The CSRF check runs first, before authentication, permissions and throttles. A request without a valid token is rejected with the generic `403` for anonymous and signed-in callers alike and never consumes a throttle slot.

### Error shapes

| Status | Body |
| --- | --- |
| `400` | `{"<field>": ["message", ...]}` for field errors, `{"non_field_errors": ["message"]}` for cross-field errors |
| `403` | `{"detail": "CSRF Failed: Fetch a token from /api/auth/csrf/ and retry."}` or `{"detail": "Authentication credentials were not provided."}` |
| `429` | `{"detail": "Request was throttled. Expected available in N seconds."}` |

### User object

```json
{
  "id": "3f0c1d1e-8a4e-4a5b-9c39-2d6a1f9b7e10",
  "email": "creator@example.com",
  "first_name": "Ada",
  "last_name": "Lovelace"
}
```

`email` is always canonical: trimmed and lowercase. All fields are read-only except `first_name` and `last_name` through `PATCH me/`.

## Endpoints

| Method | Path | Access | CSRF | Success | Throttles |
| --- | --- | --- | --- | --- | --- |
| `GET` | `csrf/` | Public | No | `200` | None |
| `POST` | `register/` | Public | Yes | `202` | `auth_register` |
| `POST` | `login/` | Public | Yes | `200` | `auth_login`, `auth_login_email` |
| `POST` | `logout/` | Public | Yes | `204` | None |
| `GET` | `me/` | Signed in | No | `200` | None |
| `PATCH` | `me/` | Signed in | Yes | `200` | None |
| `POST` | `password/change/` | Signed in | Yes | `204` | `auth_password_change` |
| `POST` | `password/reset/` | Public | Yes | `202` | `auth_password_reset`, `auth_password_reset_email` |
| `POST` | `password/reset/confirm/` | Public | Yes | `204` | `auth_password_reset_confirm` |

Public endpoints are explicit exceptions to the authenticated-by-default API policy.

### `GET /api/auth/csrf/`

Sets the `csrftoken` cookie and returns a masked token derived from the same secret. The body value is re-masked on every call, so it differs from the cookie and from previous responses; Django accepts either the body value or the cookie value in `X-CSRFToken`. Responses carry never-cache headers. Call before any unsafe request and again after login, which rotates the token.

```json
{"csrf_token": "..."}
```

### `POST /api/auth/register/`

| Field | Type | Rules |
| --- | --- | --- |
| `email` | string | Required, valid email, at most 254 characters. Canonicalized before use. |
| `password` | string | Required, at most 128 characters, whitespace preserved. Must pass Django's similarity, minimum length, common password and numeric validators. |
| `first_name` | string | Optional, at most 150 characters. |
| `last_name` | string | Optional, at most 150 characters. |

Always returns `202` with the same body, whether or not the address is registered:

```json
{"detail": "Registration received. Check your email for next steps."}
```

Validation never depends on whether the address exists, so `400` responses do not reveal it either. A new address receives a welcome email. An existing active address receives a notice that someone tried to register it. A concurrent registration for the same address is resolved by the unique constraint and treated as existing. The caller is not signed in, and the account is active immediately; there is no email verification step yet.

### `POST /api/auth/login/`

| Field | Type | Rules |
| --- | --- | --- |
| `email` | string | Required. Matched case-insensitively through canonicalization. |
| `password` | string | Required. |

Returns `200` with the user object and starts a session. Django rotates the session key and the CSRF token. Unknown email, wrong password and inactive account all return:

```json
{"non_field_errors": ["Unable to sign in with the provided email and password."]}
```

### `POST /api/auth/logout/`

No body. Ends the current session and returns `204`. Idempotent for anonymous callers, but still requires a valid CSRF token so that a third-party page cannot sign a user out.

### `GET /api/auth/me/`

Returns `200` with the signed-in user and never-cache headers, or `403` without a session.

### `PATCH /api/auth/me/`

Accepts only `first_name` and `last_name`, each at most 150 characters. Any other key is rejected rather than ignored:

```json
{"email": ["This field cannot be updated."]}
```

Returns `200` with the updated user.

### `POST /api/auth/password/change/`

| Field | Type | Rules |
| --- | --- | --- |
| `current_password` | string | Required. Must match. Otherwise `{"current_password": ["Current password is incorrect."]}`. |
| `new_password` | string | Required. Must pass the password validators, reported under `new_password`. |

Returns `204`. The current session stays signed in with a refreshed key. Every other session for the account stops authenticating, and outstanding reset links become invalid.

### `POST /api/auth/password/reset/`

| Field | Type | Rules |
| --- | --- | --- |
| `email` | string | Required, valid email, at most 254 characters. |

Always returns `202`:

```json
{"detail": "If an account exists for that email address, a password reset link has been sent."}
```

Only active accounts with a usable password receive an email. The link has the form `{DJANGO_FRONTEND_URL}/reset-password/:uid/:token`, where `uid` is the URL-safe base64 user UUID. It expires after `DJANGO_PASSWORD_RESET_TIMEOUT` seconds (one hour by default).

### `POST /api/auth/password/reset/confirm/`

| Field | Type | Rules |
| --- | --- | --- |
| `uid` | string | Required, at most 64 characters, from the link. |
| `token` | string | Required, at most 128 characters, from the link. |
| `new_password` | string | Required. Must pass the password validators. |

Returns `204`. The caller is not signed in, and every existing session for the account stops authenticating. Invalid, expired and already-used links return the same error, checked before password rules:

```json
{"non_field_errors": ["The password reset link is invalid or has expired."]}
```

Token validation and the password update run in one transaction that holds a `SELECT ... FOR UPDATE` lock on the user row. A concurrent submission of the same link waits for the lock, then reads the new password hash, which invalidates the token, so two submissions of one link cannot both succeed.

## Throttles

| Scope | Rate | Key |
| --- | --- | --- |
| `auth_register` | 5/hour | Client IP |
| `auth_login` | 10/min | Client IP |
| `auth_login_email` | 20/hour | SHA-256 of the canonical submitted email |
| `auth_password_change` | 10/hour | User ID (DRF scoped throttles key authenticated callers by user) |
| `auth_password_reset` | 5/hour | Client IP |
| `auth_password_reset_email` | 3/hour | SHA-256 of the canonical submitted email |
| `auth_password_reset_confirm` | 10/hour | Client IP |

Every request that reaches the throttle counts, including successful ones. The client IP comes from `REMOTE_ADDR` unless `DJANGO_NUM_PROXIES` declares trusted proxies, which prevents callers from evading limits by setting `X-Forwarded-For`. Counters use shared Redis. Tests isolate the cache in memory.

## Security properties

- **Credential storage.** Passwords are hashed with Django's default hasher. Session cookies are not readable by JavaScript.
- **Login CSRF.** Anonymous unsafe requests are CSRF-protected, which DRF's `SessionAuthentication` does not do on its own. This prevents a third-party page from signing a victim into an attacker's account.
- **Session fixation.** Login rotates the session key and CSRF token.
- **Revocation.** Password change and reset invalidate other sessions through Django's session hash verification. Logout deletes the server-side session.
- **Enumeration.** Registration, login and reset responses do not differ for registered and unregistered addresses. Both registration branches hash the password. Account registration notices remain synchronous. Password reset requests enqueue a delivery for eligible accounts. Timing can still differ.
- **Host header injection.** Email links use `DJANGO_FRONTEND_URL`, never the request `Host`.
- **Reset tokens.** Django's `default_token_generator`, bound to the password hash and last login. Single use holds for concurrent submissions too, because confirmation locks the user row before checking the token.
- **Logging and data.** Account services never log email addresses, passwords or tokens. Synchronous delivery failures log the user UUID and exception class only. Email throttle keys store a digest, not the address.
- **Open redirects.** The client accepts a post-login return path only if [redirect.ts](../../apps/web/src/lib/redirect.ts) confirms it is an in-app path. Absolute and protocol-relative URLs, backslashes, control characters and auth pages fall back to `/dashboard`.
- **Caching.** `csrf/` and `GET me/` send never-cache headers, and the client uses `cache: 'no-store'` on every request.

## Known limitations

- No email verification. Anyone can register an address they do not control; its owner receives a welcome email.
- Redis throttle updates are best effort under concurrency.
- Welcome and duplicate account emails are sent inside the request. Reset email is queued.
- Expired session rows need a scheduled `clearsessions` job.
- No multi-factor authentication, social login or account deletion.

## Example session with curl

Illustrative only, against the Django server directly. Replace the placeholder credentials.

```sh
jar="$(mktemp)"
token() {
  curl -fsS -b "$jar" -c "$jar" http://127.0.0.1:8001/api/auth/csrf/ |
    python -c 'import json, sys; print(json.load(sys.stdin)["csrf_token"])'
}

curl -sS -b "$jar" -c "$jar" -X POST http://127.0.0.1:8001/api/auth/login/ \
  -H "X-CSRFToken: $(token)" -H 'Content-Type: application/json' \
  -d '{"email": "you@example.com", "password": "your-local-password"}'

curl -sS -b "$jar" http://127.0.0.1:8001/api/auth/me/

curl -sS -b "$jar" -c "$jar" -X POST http://127.0.0.1:8001/api/auth/logout/ \
  -H "X-CSRFToken: $(token)" -o /dev/null -w '%{http_code}\n'
```

Omitting `X-CSRFToken` on any `POST` returns `403` with the generic `CSRF Failed:` detail.
