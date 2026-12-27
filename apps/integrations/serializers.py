"""Integrations serializers for DZ-StageTrack.

Serialization for integrations app.
"""

from rest_framework import serializers


class GitHubUsernameSerializer(serializers.Serializer):
    """Serializer for PUT /students/me/github.

    ``username`` is validated in the service (GitHub format rules);
    an empty string clears the username.
    """

    username = serializers.CharField(required=True, allow_blank=True)


class GitHubSnapshotSerializer(serializers.Serializer):
    """Cached GitHub data payload (never fetched from GitHub here)."""

    username = serializers.CharField()
    synced_at = serializers.DateTimeField(allow_null=True)
    repos = serializers.ListField(child=serializers.DictField())
    top_languages = serializers.ListField(child=serializers.DictField())
    fetched_at = serializers.DateTimeField(allow_null=True)
    stale = serializers.BooleanField()
