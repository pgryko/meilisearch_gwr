"""
Local development settings.
"""

from .base import *  # noqa: F401, F403

DEBUG = True

# Use Docker service names for hosts
DATABASES["default"]["HOST"] = "db"  # noqa: F405

MEILISEARCH_URL = "http://meilisearch:7700"
CELERY_BROKER_URL = "redis://redis:6379/0"
CELERY_RESULT_BACKEND = "redis://redis:6379/0"

# Allow all hosts in development
ALLOWED_HOSTS = ["*"]

# Local memory cache for development
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}

# Debug toolbar (optional - add django-debug-toolbar to dev dependencies if needed)
# INSTALLED_APPS += ["debug_toolbar"]
# MIDDLEWARE.insert(0, "debug_toolbar.middleware.DebugToolbarMiddleware")
# INTERNAL_IPS = ["127.0.0.1"]
