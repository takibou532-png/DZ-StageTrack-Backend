"""Integrations services for DZ-StageTrack.

Business logic for the GitHub profile enrichment.
"""

import re
from collections import Counter

from django.conf import settings
from django.db import transaction
from django.http import Http404
from django.utils import timezone

from apps.core.exceptions import (
    BusinessRuleViolation,
    ExternalServiceError,
    ValidationError,
)
from apps.integrations.github_client import GitHubClient, GitHubResultStatus
from apps.integrations.repositories import GithubSnapshotRepository
from apps.students.models import StudentProfile
from apps.students.repositories import StudentProfileRepository

GITHUB_USERNAME_MAX_LENGTH = 39
# Letters, digits and single hyphens, no leading/trailing hyphen.
_USERNAME_RE = re.compile(r"^[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*$")


def is_valid_github_username(username: str) -> bool:
    """Return True if ``username`` is a valid GitHub username."""
    if not username or len(username) > GITHUB_USERNAME_MAX_LENGTH:
        return False
    return bool(_USERNAME_RE.match(username))


def normalize_repos(raw_repos: list) -> list[dict]:
    """Keep only the fields we store for each repository."""
    repos = []
    for repo in raw_repos or []:
        if not isinstance(repo, dict):
            continue
        repos.append(
            {
                "name": repo.get("name"),
                "description": repo.get("description"),
                "url": repo.get("html_url") or repo.get("url"),
                "language": repo.get("language"),
                "stars": repo.get("stargazers_count") or 0,
                "updated_at": repo.get("updated_at"),
            }
        )
    return repos


def compute_top_languages(raw_repos: list) -> list[dict]:
    """Count the main language of each non-fork repo, highest first."""
    counts: Counter = Counter()
    for repo in raw_repos or []:
        if not isinstance(repo, dict):
            continue
        if repo.get("fork"):
            continue
        language = repo.get("language")
        if language:
            counts[language] += 1
    ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [{"language": language, "count": count} for language, count in ordered]


class GitHubService:
    """Service for GitHub profile enrichment."""

    @staticmethod
    def _invalid_username_error() -> ValidationError:
        return ValidationError(
            detail="Invalid GitHub username.",
            details={"username": "Invalid GitHub username."},
        )

    @staticmethod
    def set_username(profile: StudentProfile, username: str) -> StudentProfile:
        """Set or clear the GitHub username of a student profile.

        An empty string clears it. Changing or clearing the username
        deletes the old snapshot and resets github_synced_at.
        """
        username = username or ""

        if username != "" and not is_valid_github_username(username):
            raise GitHubService._invalid_username_error()

        old_username = profile.github_username or ""
        if username == old_username:
            return profile

        with transaction.atomic():
            GithubSnapshotRepository.delete_for_student(profile)
            profile = StudentProfileRepository.update(
                profile,
                github_username=username,
                github_synced_at=None,
            )
        return profile

    @staticmethod
    def _payload(profile: StudentProfile, snapshot, stale: bool = False) -> dict:
        """Build the API payload for a profile + snapshot."""
        if snapshot is None:
            return {
                "username": profile.github_username or "",
                "synced_at": profile.github_synced_at,
                "repos": [],
                "top_languages": [],
                "fetched_at": None,
                "stale": stale,
            }
        return {
            "username": profile.github_username or "",
            "synced_at": profile.github_synced_at,
            "repos": snapshot.repos,
            "top_languages": snapshot.top_languages,
            "fetched_at": snapshot.fetched_at,
            "stale": stale,
        }

    @staticmethod
    def get_cached(profile: StudentProfile) -> dict:
        """Return the cached GitHub data (never calls GitHub)."""
        snapshot = GithubSnapshotRepository.get_by_student(profile)
        return GitHubService._payload(profile, snapshot, stale=False)

    @staticmethod
    def get_candidate_github(profile: StudentProfile | None) -> dict | None:
        """Return the cached GitHub data for a candidate (or None)."""
        if profile is None:
            return None
        snapshot = GithubSnapshotRepository.get_by_student(profile)
        if snapshot is None:
            return None
        return {
            "username": profile.github_username or "",
            "repos": snapshot.repos,
            "top_languages": snapshot.top_languages,
            "fetched_at": snapshot.fetched_at,
        }

    @staticmethod
    def refresh(profile: StudentProfile) -> dict:
        """Refresh the GitHub snapshot for a student profile."""
        username = profile.github_username or ""
        if not username:
            raise BusinessRuleViolation(
                detail="No GitHub username is set.",
                details={"username": "No GitHub username is set."},
            )

        # Validate before putting the username in a URL.
        if not is_valid_github_username(username):
            raise GitHubService._invalid_username_error()

        snapshot = GithubSnapshotRepository.get_by_student(profile)
        now = timezone.now()
        ttl_seconds = getattr(settings, "GITHUB_CACHE_TTL_SECONDS", 300)

        # Cache hit: return the snapshot without calling GitHub.
        if snapshot is not None:
            age = (now - snapshot.fetched_at).total_seconds()
            if age < ttl_seconds:
                return GitHubService._payload(profile, snapshot, stale=False)

        client = GitHubClient()
        result = client.fetch_repositories(
            username, etag=snapshot.etag if snapshot is not None else ""
        )

        if result.status == GitHubResultStatus.OK:
            raw_repos = result.repos
            repos = normalize_repos(raw_repos)
            top_languages = compute_top_languages(raw_repos)
            with transaction.atomic():
                snapshot = GithubSnapshotRepository.upsert(
                    profile,
                    repos=repos,
                    top_languages=top_languages,
                    fetched_at=now,
                    etag=result.etag or "",
                )
                profile = StudentProfileRepository.update(
                    profile, github_synced_at=now
                )
            return GitHubService._payload(profile, snapshot, stale=False)

        if result.status == GitHubResultStatus.NOT_MODIFIED:
            if snapshot is None:
                raise ExternalServiceError(
                    detail="GitHub data is temporarily unavailable."
                )
            # On 304, only update fetched_at.
            snapshot = GithubSnapshotRepository.update_fetched_at(snapshot, now)
            return GitHubService._payload(profile, snapshot, stale=False)

        if result.status == GitHubResultStatus.USER_NOT_FOUND:
            raise Http404("GitHub user not found.")

        # Rate limited or unavailable: serve stale data if we have some.
        if snapshot is not None:
            return GitHubService._payload(profile, snapshot, stale=True)

        raise ExternalServiceError(
            detail="GitHub is temporarily unavailable."
        )
