import hashlib
from collections.abc import Mapping

from rest_framework.throttling import SimpleRateThrottle

from .managers import canonicalize_email


class EmailRateThrottle(SimpleRateThrottle):
    """Rate limit keyed on the submitted email address rather than the client IP.

    Complements ``ScopedRateThrottle`` (per IP) so that one account cannot be targeted
    from many addresses. The scope comes from the view's ``email_throttle_scope``. The
    cache key holds a SHA-256 digest, never the address itself.
    """

    scope_attr = "email_throttle_scope"

    def __init__(self) -> None:
        # Rate is resolved per view in allow_request, as ScopedRateThrottle does.
        pass

    def allow_request(self, request, view) -> bool:
        self.scope = getattr(view, self.scope_attr, None)
        if not self.scope:
            return True
        self.rate = self.get_rate()
        self.num_requests, self.duration = self.parse_rate(self.rate)
        return super().allow_request(request, view)

    def get_cache_key(self, request, view) -> str | None:
        data = request.data
        email = data.get("email") if isinstance(data, Mapping) else None
        if not isinstance(email, str):
            return None
        canonical = canonicalize_email(email)
        if not canonical:
            return None
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": digest}
