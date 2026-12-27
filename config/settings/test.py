"""
Test settings for DZ-StageTrack.

Extends base settings with test-specific configuration.
Uses a fast Argon2 hasher for tests while keeping the algorithm secure.
"""

from django.contrib.auth.hashers import Argon2PasswordHasher

from .base import *  # noqa: F403,F401


class FastArgon2PasswordHasher(Argon2PasswordHasher):
    """
    Argon2 hasher with reduced cost parameters for faster tests.

    Uses time_cost=1, memory_cost=8, parallelism=1
    instead of the default secure parameters.
    """

    # Reduced cost parameters for testing
    time_cost = 1
    memory_cost = 8
    parallelism = 1


# Use fast Argon2 hasher for tests only
PASSWORD_HASHERS = [
    "config.settings.test.FastArgon2PasswordHasher",
]


# Disable migrations for faster tests
class DisableMigrations:
    def __contains__(self, item):
        return True

    def __getitem__(self, item):
        return None


MIGRATION_MODULES = DisableMigrations()

# Uses Neon PostgreSQL (dev branch) from base.py via DATABASE_URL
# No SQLite fallback - tests run against the same database engine

# Disable password validators for faster tests
AUTH_PASSWORD_VALIDATORS = []

# Email backend for tests
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# Disable throttling in tests by setting very high rates
REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_THROTTLE_CLASSES": [],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "10000/min",
        "user": "10000/min",
        "auth": "10000/min",
    },
}

# Disable logging during tests
LOGGING = {
    "version": 1,
    "disable_existing_loggers": True,
}
