"""Integrations repositories for DZ-StageTrack.

All ORM queries for integrations app.
"""

from apps.integrations.models import GithubSnapshot


class GithubSnapshotRepository:
    """Repository for GithubSnapshot model operations."""

    @staticmethod
    def get_by_student(student_profile) -> GithubSnapshot | None:
        """Get the GitHub snapshot for a student profile (or None)."""
        try:
            return GithubSnapshot.objects.select_related("student").get(
                student=student_profile
            )
        except GithubSnapshot.DoesNotExist:
            return None

    @staticmethod
    def upsert(
        student_profile,
        *,
        repos: list,
        top_languages: list,
        fetched_at,
        etag: str = "",
    ) -> GithubSnapshot:
        """Create or update the snapshot for a student profile."""
        snapshot, _ = GithubSnapshot.objects.update_or_create(
            student=student_profile,
            defaults={
                "repos": repos,
                "top_languages": top_languages,
                "fetched_at": fetched_at,
                "etag": etag or "",
            },
        )
        return snapshot

    @staticmethod
    def update_fetched_at(snapshot: GithubSnapshot, fetched_at) -> GithubSnapshot:
        """Update only the fetched_at timestamp of a snapshot."""
        snapshot.fetched_at = fetched_at
        snapshot.save(update_fields=["fetched_at", "updated_at"])
        return snapshot

    @staticmethod
    def delete_for_student(student_profile) -> None:
        """Delete the snapshot for a student profile, if any."""
        GithubSnapshot.objects.filter(student=student_profile).delete()
