"""Unit tests for the GitHub integration helpers and client."""

import httpx
import pytest

from apps.integrations.github_client import (
    GitHubClient,
    GitHubFetchResult,
    GitHubResultStatus,
)
from apps.integrations.services import (
    compute_top_languages,
    is_valid_github_username,
    normalize_repos,
)


class FakeResponse:
    """Minimal httpx.Response stand-in."""

    def __init__(self, status_code=200, json_data=None, headers=None):
        self.status_code = status_code
        self._json = json_data
        self.headers = headers or {}

    def json(self):
        if isinstance(self._json, Exception):
            raise self._json
        return self._json


# ----------------------------------------------------------------------
# Username validation
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "username",
    ["a", "octocat", "Octo-Cat", "user-123", "a" * 39, "a-b-c"],
)
def test_valid_usernames(username):
    assert is_valid_github_username(username) is True


@pytest.mark.parametrize(
    "username",
    [
        "",
        "-octocat",
        "octocat-",
        "octo--cat",
        "octo_cat",
        "octo.cat",
        "octo cat",
        "a" * 40,
        "octo/cat",
        "octo?cat",
    ],
)
def test_invalid_usernames(username):
    assert is_valid_github_username(username) is False


# ----------------------------------------------------------------------
# Language counting and normalization
# ----------------------------------------------------------------------


def test_top_languages_excludes_forks_and_nulls_highest_first():
    raw = [
        {"name": "a", "language": "Python", "fork": False},
        {"name": "b", "language": "Python", "fork": False},
        {"name": "c", "language": "JavaScript", "fork": False},
        {"name": "d", "language": "Rust", "fork": True},
        {"name": "e", "language": None, "fork": False},
        {"name": "f", "language": "JavaScript", "fork": False},
        {"name": "g", "language": "JavaScript", "fork": False},
        {"name": "h", "language": "C", "fork": False},
    ]
    assert compute_top_languages(raw) == [
        {"language": "JavaScript", "count": 3},
        {"language": "Python", "count": 2},
        {"language": "C", "count": 1},
    ]


def test_top_languages_empty():
    assert compute_top_languages([]) == []


def test_normalize_repos_keeps_expected_fields():
    raw = [
        {
            "name": "alpha",
            "description": "A",
            "html_url": "https://github.com/u/alpha",
            "url": "https://api.github.com/repos/u/alpha",
            "language": "Python",
            "stargazers_count": 12,
            "updated_at": "2024-01-01T00:00:00Z",
            "fork": False,
            "extra": "ignored",
        }
    ]
    assert normalize_repos(raw) == [
        {
            "name": "alpha",
            "description": "A",
            "url": "https://github.com/u/alpha",
            "language": "Python",
            "stars": 12,
            "updated_at": "2024-01-01T00:00:00Z",
        }
    ]


# ----------------------------------------------------------------------
# GitHubClient
# ----------------------------------------------------------------------


def _patch_get(monkeypatch, response=None, exc=None):
    calls = []

    def fake_get(url, params=None, headers=None, timeout=None):
        calls.append(
            {"url": url, "params": params, "headers": headers, "timeout": timeout}
        )
        if exc is not None:
            raise exc
        return response

    monkeypatch.setattr("apps.integrations.github_client.httpx.get", fake_get)
    return calls


class TestGitHubClient:
    def test_fetch_ok(self, monkeypatch, settings):
        settings.GITHUB_TOKEN = "secret-token"
        settings.GITHUB_API_TIMEOUT_SECONDS = 7
        repos = [{"name": "alpha"}]
        calls = _patch_get(
            monkeypatch,
            response=FakeResponse(
                status_code=200,
                json_data=repos,
                headers={"ETag": '"etag-1"'},
            ),
        )

        result = GitHubClient().fetch_repositories("octocat")

        assert isinstance(result, GitHubFetchResult)
        assert result.status == GitHubResultStatus.OK
        assert result.repos == repos
        assert result.etag == '"etag-1"'
        assert calls == [
            {
                "url": "https://api.github.com/users/octocat/repos",
                "params": {"per_page": 100, "sort": "updated"},
                "headers": {
                    "Accept": "application/vnd.github+json",
                    "X-GitHub-Api-Version": "2022-11-28",
                    "Authorization": "Bearer secret-token",
                },
                "timeout": 7,
            }
        ]

    def test_fetch_without_token_has_no_authorization_header(
        self, monkeypatch, settings
    ):
        settings.GITHUB_TOKEN = None
        calls = _patch_get(
            monkeypatch, response=FakeResponse(status_code=200, json_data=[])
        )

        result = GitHubClient().fetch_repositories("octocat")

        assert result.status == GitHubResultStatus.OK
        assert "Authorization" not in calls[0]["headers"]

    def test_fetch_sends_if_none_match_when_etag_present(self, monkeypatch, settings):
        settings.GITHUB_TOKEN = None
        calls = _patch_get(
            monkeypatch,
            response=FakeResponse(status_code=304, headers={"ETag": '"etag-1"'}),
        )

        result = GitHubClient().fetch_repositories("octocat", etag='"etag-1"')

        assert result.status == GitHubResultStatus.NOT_MODIFIED
        assert calls[0]["headers"]["If-None-Match"] == '"etag-1"'

    def test_fetch_not_modified_without_etag_does_not_send_header(
        self, monkeypatch, settings
    ):
        settings.GITHUB_TOKEN = None
        calls = _patch_get(
            monkeypatch, response=FakeResponse(status_code=304)
        )
        GitHubClient().fetch_repositories("octocat", etag="")
        assert "If-None-Match" not in calls[0]["headers"]

    @pytest.mark.parametrize(
        ("status_code", "expected"),
        [
            (404, GitHubResultStatus.USER_NOT_FOUND),
            (429, GitHubResultStatus.RATE_LIMITED),
            (403, GitHubResultStatus.RATE_LIMITED),
            (500, GitHubResultStatus.UNAVAILABLE),
            (502, GitHubResultStatus.UNAVAILABLE),
            (422, GitHubResultStatus.UNAVAILABLE),
        ],
    )
    def test_fetch_error_status_mapping(
        self, monkeypatch, settings, status_code, expected
    ):
        settings.GITHUB_TOKEN = None
        _patch_get(
            monkeypatch,
            response=FakeResponse(
                status_code=status_code, json_data={"message": "err"}
            ),
        )
        result = GitHubClient().fetch_repositories("octocat")
        assert result.status == expected

    def test_fetch_timeout_returns_unavailable(self, monkeypatch, settings):
        settings.GITHUB_TOKEN = None
        _patch_get(monkeypatch, exc=httpx.TimeoutException("timed out"))
        result = GitHubClient().fetch_repositories("octocat")
        assert result.status == GitHubResultStatus.UNAVAILABLE

    def test_fetch_connection_error_returns_unavailable(self, monkeypatch, settings):
        settings.GITHUB_TOKEN = None
        _patch_get(monkeypatch, exc=httpx.ConnectError("boom"))
        result = GitHubClient().fetch_repositories("octocat")
        assert result.status == GitHubResultStatus.UNAVAILABLE

    def test_fetch_invalid_json_returns_unavailable(self, monkeypatch, settings):
        settings.GITHUB_TOKEN = None
        _patch_get(
            monkeypatch,
            response=FakeResponse(status_code=200, json_data=ValueError("bad json")),
        )
        result = GitHubClient().fetch_repositories("octocat")
        assert result.status == GitHubResultStatus.UNAVAILABLE

    def test_fetch_non_list_payload_returns_unavailable(self, monkeypatch, settings):
        settings.GITHUB_TOKEN = None
        _patch_get(
            monkeypatch,
            response=FakeResponse(status_code=200, json_data={"message": "oops"}),
        )
        result = GitHubClient().fetch_repositories("octocat")
        assert result.status == GitHubResultStatus.UNAVAILABLE
