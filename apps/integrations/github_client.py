"""GitHub API client for DZ-StageTrack.

Thin HTTP client around the GitHub REST API. Contains no ORM access and
no business logic: it performs the request and maps the outcome to a
GitHubFetchResult with a clear status.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any
from urllib.parse import quote

import httpx
from django.conf import settings


class GitHubResultStatus(str, Enum):
    """Possible outcomes of a GitHub repositories fetch."""

    OK = "ok"
    NOT_MODIFIED = "not_modified"
    USER_NOT_FOUND = "user_not_found"
    RATE_LIMITED = "rate_limited"
    UNAVAILABLE = "unavailable"


@dataclass
class GitHubFetchResult:
    """Result of a GitHub repositories fetch."""

    status: GitHubResultStatus
    repos: list[dict[str, Any]] = field(default_factory=list)
    etag: str = ""


class GitHubClient:
    """Client for the GitHub REST API."""

    base_url = "https://api.github.com"
    per_page = 100

    def __init__(self) -> None:
        self.timeout = settings.GITHUB_API_TIMEOUT_SECONDS
        self.token = getattr(settings, "GITHUB_TOKEN", None)

    def _headers(self, etag: str = "") -> dict[str, str]:
        """Build request headers (token only if set; never logged)."""
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if etag:
            headers["If-None-Match"] = etag
        return headers

    def fetch_repositories(
        self, username: str, etag: str = ""
    ) -> GitHubFetchResult:
        """Fetch public repositories for a GitHub username.

        Calls
        ``GET /users/{username}/repos?per_page=100&sort=updated``
        with the configured timeout and optional auth/If-None-Match.
        """
        url = f"{self.base_url}/users/{quote(username, safe='')}/repos"
        params = {"per_page": self.per_page, "sort": "updated"}

        try:
            response = httpx.get(
                url,
                params=params,
                headers=self._headers(etag),
                timeout=self.timeout,
            )
        except httpx.HTTPError:
            return GitHubFetchResult(status=GitHubResultStatus.UNAVAILABLE)

        status_code = response.status_code

        if status_code == 304:
            return GitHubFetchResult(
                status=GitHubResultStatus.NOT_MODIFIED,
                etag=response.headers.get("ETag", etag),
            )
        if status_code == 404:
            return GitHubFetchResult(status=GitHubResultStatus.USER_NOT_FOUND)
        if status_code in (403, 429):
            return GitHubFetchResult(status=GitHubResultStatus.RATE_LIMITED)
        if status_code == 200:
            try:
                payload = response.json()
            except ValueError:
                return GitHubFetchResult(status=GitHubResultStatus.UNAVAILABLE)
            if not isinstance(payload, list):
                return GitHubFetchResult(status=GitHubResultStatus.UNAVAILABLE)
            return GitHubFetchResult(
                status=GitHubResultStatus.OK,
                repos=payload,
                etag=response.headers.get("ETag", ""),
            )

        return GitHubFetchResult(status=GitHubResultStatus.UNAVAILABLE)
