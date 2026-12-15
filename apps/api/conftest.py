from django.conf import settings

# Tests clear the throttle cache. Never flush a running deployment.
settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
