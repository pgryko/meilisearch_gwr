"""
Test settings.
"""

import os

from .base import *  # noqa: F401, F403

DEBUG = False

# Use a faster password hasher for tests
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

# For local testing without PostGIS, use SQLite with SpatiaLite
# For full geo tests, run in Docker with PostGIS
if os.environ.get("USE_POSTGIS_TESTS", "false").lower() == "true":
    DATABASES = {
        "default": {
            "ENGINE": "django.contrib.gis.db.backends.postgis",
            "NAME": os.environ.get("POSTGRES_DB", "test_gwr"),
            "USER": os.environ.get("POSTGRES_USER", "gwr"),
            "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "gwr"),
            "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
            "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        }
    }
else:
    # Use standard SQLite for non-geo tests
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": ":memory:",
        }
    }
    # Remove GeoDjango from installed apps for SQLite tests
    INSTALLED_APPS = [  # noqa: F405
        app
        for app in INSTALLED_APPS
        if app != "django.contrib.gis"  # noqa: F405
    ]


# Disable migrations for faster tests
class DisableMigrations:
    def __contains__(self, item):
        return True

    def __getitem__(self, item):
        return None


MIGRATION_MODULES = DisableMigrations()

# Meilisearch test configuration
MEILISEARCH_URL = os.environ.get("MEILISEARCH_URL", "http://localhost:7700")
MEILISEARCH_KEY = "test_master_key"

# Celery - run tasks synchronously in tests
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
