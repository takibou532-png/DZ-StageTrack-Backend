"""Integration tests for GitHub profile enrichment endpoints."""

from datetime import date, timedelta

import pytest
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.applications.models import Application
from apps.companies.models import CompanyProfile
from apps.integrations.github_client import (
    GitHubClient,
    GitHubFetchResult,
    GitHubResultStatus,
)
from apps.integrations.models import GithubSnapshot
from apps.offers.models import InternshipOffer
from apps.students.models import StudentProfile

RAW_REPOS = [
    {
        "name": "alpha",
        "description": "Alpha project",
        "html_url": "https://github.com/octocat/alpha",
        "language": "Python",
        "stargazers_count": 10,
        "updated_at": "2024-01-01T00:00:00Z",
        "fork": False,
    },
    {
        "name": "beta",
        "description": None,
        "html_url": "https://github.com/octocat/beta",
        "language": "Python",
        "stargazers_count": 3,
        "updated_at": "2024-01-02T00:00:00Z",
        "fork": False,
    },
    {
        "name": "gamma",
        "description": "Gamma project",
        "html_url": "https://github.com/octocat/gamma",
        "language": "JavaScript",
        "stargazers_count": 1,
        "updated_at": "2024-01-03T00:00:00Z",
        "fork": False,
    },
    {
        "name": "delta",
        "description": "A fork",
        "html_url": "https://github.com/octocat/delta",
        "language": "Rust",
        "stargazers_count": 0,
        "updated_at": "2024-01-04T00:00:00Z",
        "fork": True,
    },
    {
        "name": "epsilon",
        "description": None,
        "html_url": "https://github.com/octocat/epsilon",
        "language": None,
        "stargazers_count": 0,
        "updated_at": "2024-01-05T00:00:00Z",
        "fork": False,
    },
]

EXPECTED_TOP_LANGUAGES = [
    {"language": "Python", "count": 2},
    {"language": "JavaScript", "count": 1},
]


def ok_result(etag='"etag-1"', repos=None):
    return GitHubFetchResult(
        status=GitHubResultStatus.OK,
        repos=RAW_REPOS if repos is None else repos,
        etag=etag,
    )


@pytest.mark.django_db
class TestGitHubEndpoints:
    """Integration tests for the GitHub endpoints and candidate data."""

    def setup_method(self):
        self.client = APIClient()

        self.company_user = User.objects.create_user(
            email="company@test.com", password="pass1234", role=UserRole.COMPANY
        )
        self.student_user = User.objects.create_user(
            email="student@test.com", password="pass1234", role=UserRole.STUDENT
        )
        self.student_user2 = User.objects.create_user(
            email="student2@test.com", password="pass1234", role=UserRole.STUDENT
        )
        self.admin_user = User.objects.create_user(
            email="admin@test.com", password="pass1234", role=UserRole.ADMIN
        )

        self.company = CompanyProfile.objects.create(
            user=self.company_user, name="Tech Corp", sector="Technology", wilaya="Alger"
        )
        self.student_profile = StudentProfile.objects.create(
            user=self.student_user, first_name="Amina", last_name="Test"
        )
        self.student_profile2 = StudentProfile.objects.create(
            user=self.student_user2, first_name="Bilal", last_name="Other"
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _auth(self, user):
        self.client.force_authenticate(user=user)

    def _set_username(self, username):
        return self.client.put(
            "/api/v1/students/me/github", {"username": username}, format="json"
        )

    def _refresh(self):
        return self.client.post("/api/v1/students/me/github/refresh")

    def _get_cached(self):
        return self.client.get("/api/v1/students/me/github")

    def _mock_fetch(self, monkeypatch, result=None, side_effect=None):
        calls = []

        def fake_fetch(client_self, username, etag=""):
            calls.append({"username": username, "etag": etag})
            if side_effect is not None:
                return side_effect(username, etag)
            return result

        monkeypatch.setattr(GitHubClient, "fetch_repositories", fake_fetch)
        return calls

    def _forbid_github(self, monkeypatch):
        def boom(*args, **kwargs):
            raise AssertionError("GitHub must not be called")

        monkeypatch.setattr(GitHubClient, "fetch_repositories", boom)

    def _populate_snapshot(self, monkeypatch, etag='"etag-1"'):
        """Set username + do a first successful refresh."""
        self._auth(self.student_user)
        assert self._set_username("octocat").status_code == status.HTTP_200_OK
        calls = self._mock_fetch(monkeypatch, result=ok_result(etag=etag))
        response = self._refresh()
        assert response.status_code == status.HTTP_200_OK
        assert len(calls) == 1
        return GithubSnapshot.objects.get(student=self.student_profile)

    def _age_snapshot(self, snapshot, seconds=600):
        snapshot.fetched_at = timezone.now() - timedelta(seconds=seconds)
        snapshot.save(update_fields=["fetched_at"])
        return snapshot

    # ------------------------------------------------------------------
    # Username management
    # ------------------------------------------------------------------

    def test_set_valid_username_saves_it_without_calling_github(self, monkeypatch):
        self._forbid_github(monkeypatch)
        self._auth(self.student_user)

        response = self._set_username("Octo-Cat")

        assert response.status_code == status.HTTP_200_OK
        assert response.data["username"] == "Octo-Cat"
        assert response.data["synced_at"] is None
        assert response.data["repos"] == []
        assert response.data["top_languages"] == []
        assert response.data["fetched_at"] is None
        assert response.data["stale"] is False
        self.student_profile.refresh_from_db()
        assert self.student_profile.github_username == "Octo-Cat"
        assert self.student_profile.github_synced_at is None

    @pytest.mark.parametrize(
        "bad_username",
        [
            "-octocat",
            "octocat-",
            "octo--cat",
            "octo_cat",
            "octo cat",
            "octo.cat",
            "a" * 40,
        ],
    )
    def test_invalid_username_returns_400(self, bad_username):
        self._auth(self.student_user)
        response = self._set_username(bad_username)
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error"]["code"] == "validation_error"
        self.student_profile.refresh_from_db()
        assert self.student_profile.github_username == ""

    def test_clear_username_deletes_snapshot_and_resets_synced_at(self, monkeypatch):
        snapshot = self._populate_snapshot(monkeypatch)
        self.student_profile.refresh_from_db()
        assert self.student_profile.github_synced_at is not None

        response = self._set_username("")

        assert response.status_code == status.HTTP_200_OK
        assert response.data["username"] == ""
        assert response.data["repos"] == []
        self.student_profile.refresh_from_db()
        assert self.student_profile.github_username == ""
        assert self.student_profile.github_synced_at is None
        assert not GithubSnapshot.objects.filter(id=snapshot.id).exists()

    def test_change_username_deletes_old_snapshot_and_resets_synced_at(
        self, monkeypatch
    ):
        snapshot = self._populate_snapshot(monkeypatch)

        response = self._set_username("newuser")

        assert response.status_code == status.HTTP_200_OK
        assert response.data["username"] == "newuser"
        assert response.data["repos"] == []
        self.student_profile.refresh_from_db()
        assert self.student_profile.github_username == "newuser"
        assert self.student_profile.github_synced_at is None
        assert not GithubSnapshot.objects.filter(id=snapshot.id).exists()

    def test_same_username_keeps_snapshot(self, monkeypatch):
        snapshot = self._populate_snapshot(monkeypatch)
        self.student_profile.refresh_from_db()
        synced_at = self.student_profile.github_synced_at

        response = self._set_username("octocat")

        assert response.status_code == status.HTTP_200_OK
        assert response.data["repos"] != []
        self.student_profile.refresh_from_db()
        assert self.student_profile.github_synced_at == synced_at
        assert GithubSnapshot.objects.filter(id=snapshot.id).exists()

    # ------------------------------------------------------------------
    # Refresh rules
    # ------------------------------------------------------------------

    def test_refresh_without_username_returns_422(self, monkeypatch):
        self._forbid_github(monkeypatch)
        self._auth(self.student_user)

        response = self._refresh()

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        assert response.data["error"]["code"] == "business_rule_violation"
        assert not GithubSnapshot.objects.exists()

    def test_first_fetch_saves_snapshot_and_returns_normalized_data(
        self, monkeypatch
    ):
        self._auth(self.student_user)
        assert self._set_username("octocat").status_code == status.HTTP_200_OK
        calls = self._mock_fetch(monkeypatch, result=ok_result())

        response = self._refresh()

        assert response.status_code == status.HTTP_200_OK
        assert calls == [{"username": "octocat", "etag": ""}]
        assert response.data["username"] == "octocat"
        assert response.data["stale"] is False
        assert response.data["fetched_at"] is not None
        assert response.data["synced_at"] is not None
        assert response.data["top_languages"] == EXPECTED_TOP_LANGUAGES

        repos = response.data["repos"]
        assert len(repos) == len(RAW_REPOS)
        assert repos[0] == {
            "name": "alpha",
            "description": "Alpha project",
            "url": "https://github.com/octocat/alpha",
            "language": "Python",
            "stars": 10,
            "updated_at": "2024-01-01T00:00:00Z",
        }
        assert set(repos[0].keys()) == {
            "name",
            "description",
            "url",
            "language",
            "stars",
            "updated_at",
        }

        snapshot = GithubSnapshot.objects.get(student=self.student_profile)
        assert snapshot.etag == '"etag-1"'
        assert snapshot.top_languages == EXPECTED_TOP_LANGUAGES
        assert len(snapshot.repos) == len(RAW_REPOS)
        self.student_profile.refresh_from_db()
        assert self.student_profile.github_synced_at is not None

    def test_cache_hit_returns_snapshot_without_calling_github(self, monkeypatch):
        snapshot = self._populate_snapshot(monkeypatch)
        old_fetched_at = snapshot.fetched_at
        calls = self._mock_fetch(monkeypatch, result=ok_result())

        response = self._refresh()

        assert response.status_code == status.HTTP_200_OK
        assert calls == []
        assert response.data["stale"] is False
        assert response.data["top_languages"] == EXPECTED_TOP_LANGUAGES
        snapshot.refresh_from_db()
        assert snapshot.fetched_at == old_fetched_at

    def test_expired_cache_calls_github_with_etag(self, monkeypatch):
        snapshot = self._populate_snapshot(monkeypatch, etag='"etag-1"')
        self._age_snapshot(snapshot)

        new_repos = [
            {
                "name": "zeta",
                "description": "Zeta",
                "html_url": "https://github.com/octocat/zeta",
                "language": "Go",
                "stargazers_count": 5,
                "updated_at": "2024-02-01T00:00:00Z",
                "fork": False,
            }
        ]
        calls = self._mock_fetch(
            monkeypatch,
            result=GitHubFetchResult(
                status=GitHubResultStatus.OK,
                repos=new_repos,
                etag='"etag-2"',
            ),
        )

        response = self._refresh()

        assert response.status_code == status.HTTP_200_OK
        assert calls == [{"username": "octocat", "etag": '"etag-1"'}]
        assert response.data["repos"][0]["name"] == "zeta"
        assert response.data["top_languages"] == [{"language": "Go", "count": 1}]
        snapshot.refresh_from_db()
        assert snapshot.etag == '"etag-2"'
        assert snapshot.repos[0]["name"] == "zeta"

    def test_304_updates_only_fetched_at(self, monkeypatch):
        snapshot = self._populate_snapshot(monkeypatch, etag='"etag-1"')
        self._age_snapshot(snapshot)
        snapshot.refresh_from_db()
        old_fetched_at = snapshot.fetched_at
        old_repos = snapshot.repos
        old_etag = snapshot.etag
        self.student_profile.refresh_from_db()
        old_synced_at = self.student_profile.github_synced_at

        calls = self._mock_fetch(
            monkeypatch,
            result=GitHubFetchResult(status=GitHubResultStatus.NOT_MODIFIED),
        )

        response = self._refresh()

        assert response.status_code == status.HTTP_200_OK
        assert calls == [{"username": "octocat", "etag": '"etag-1"'}]
        assert response.data["stale"] is False
        assert response.data["repos"] == old_repos
        snapshot.refresh_from_db()
        assert snapshot.fetched_at > old_fetched_at
        assert snapshot.repos == old_repos
        assert snapshot.top_languages == EXPECTED_TOP_LANGUAGES
        assert snapshot.etag == old_etag
        self.student_profile.refresh_from_db()
        assert self.student_profile.github_synced_at == old_synced_at

    def test_unknown_github_user_returns_404(self, monkeypatch):
        self._auth(self.student_user)
        assert self._set_username("ghost-user").status_code == status.HTTP_200_OK
        self._mock_fetch(
            monkeypatch,
            result=GitHubFetchResult(status=GitHubResultStatus.USER_NOT_FOUND),
        )

        response = self._refresh()

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.data["error"]["code"] == "not_found"
        assert not GithubSnapshot.objects.exists()

    def test_unknown_github_user_with_cache_returns_404(self, monkeypatch):
        snapshot = self._populate_snapshot(monkeypatch)
        self._age_snapshot(snapshot)
        self._mock_fetch(
            monkeypatch,
            result=GitHubFetchResult(status=GitHubResultStatus.USER_NOT_FOUND),
        )

        response = self._refresh()

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_rate_limit_with_cache_returns_stale_snapshot(self, monkeypatch):
        snapshot = self._populate_snapshot(monkeypatch)
        self._age_snapshot(snapshot)
        snapshot.refresh_from_db()
        old_fetched_at = snapshot.fetched_at
        self._mock_fetch(
            monkeypatch,
            result=GitHubFetchResult(status=GitHubResultStatus.RATE_LIMITED),
        )

        response = self._refresh()

        assert response.status_code == status.HTTP_200_OK
        assert response.data["stale"] is True
        assert response.data["top_languages"] == EXPECTED_TOP_LANGUAGES
        assert len(response.data["repos"]) == len(RAW_REPOS)
        snapshot.refresh_from_db()
        assert snapshot.fetched_at == old_fetched_at

    def test_rate_limit_without_cache_returns_503(self, monkeypatch):
        self._auth(self.student_user)
        assert self._set_username("octocat").status_code == status.HTTP_200_OK
        self._mock_fetch(
            monkeypatch,
            result=GitHubFetchResult(status=GitHubResultStatus.RATE_LIMITED),
        )

        response = self._refresh()

        assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
        assert response.data["error"]["code"] == "external_service_error"
        assert not GithubSnapshot.objects.exists()

    def test_unavailable_without_cache_returns_503(self, monkeypatch):
        self._auth(self.student_user)
        assert self._set_username("octocat").status_code == status.HTTP_200_OK
        self._mock_fetch(
            monkeypatch,
            result=GitHubFetchResult(status=GitHubResultStatus.UNAVAILABLE),
        )

        response = self._refresh()

        assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
        assert response.data["error"]["code"] == "external_service_error"

    def test_unavailable_with_cache_returns_stale_snapshot(self, monkeypatch):
        snapshot = self._populate_snapshot(monkeypatch)
        self._age_snapshot(snapshot)
        self._mock_fetch(
            monkeypatch,
            result=GitHubFetchResult(status=GitHubResultStatus.UNAVAILABLE),
        )

        response = self._refresh()

        assert response.status_code == status.HTTP_200_OK
        assert response.data["stale"] is True

    def test_304_without_snapshot_returns_503(self, monkeypatch):
        self._auth(self.student_user)
        assert self._set_username("octocat").status_code == status.HTTP_200_OK
        self._mock_fetch(
            monkeypatch,
            result=GitHubFetchResult(status=GitHubResultStatus.NOT_MODIFIED),
        )

        response = self._refresh()

        assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
        assert response.data["error"]["code"] == "external_service_error"

    # ------------------------------------------------------------------
    # GET cached data and role checks
    # ------------------------------------------------------------------

    def test_get_cached_returns_snapshot_without_calling_github(self, monkeypatch):
        self._populate_snapshot(monkeypatch)
        self._forbid_github(monkeypatch)

        response = self._get_cached()

        assert response.status_code == status.HTTP_200_OK
        assert response.data["username"] == "octocat"
        assert response.data["stale"] is False
        assert response.data["top_languages"] == EXPECTED_TOP_LANGUAGES
        assert len(response.data["repos"]) == len(RAW_REPOS)

    def test_get_cached_without_snapshot_returns_empty_payload(self, monkeypatch):
        self._forbid_github(monkeypatch)
        self._auth(self.student_user)
        assert self._set_username("octocat").status_code == status.HTTP_200_OK

        response = self._get_cached()

        assert response.status_code == status.HTTP_200_OK
        assert response.data["username"] == "octocat"
        assert response.data["repos"] == []
        assert response.data["top_languages"] == []
        assert response.data["fetched_at"] is None
        assert response.data["synced_at"] is None
        assert response.data["stale"] is False

    def test_role_checks_anonymous_401(self):
        assert self._get_cached().status_code == status.HTTP_401_UNAUTHORIZED
        assert (
            self._set_username("octocat").status_code == status.HTTP_401_UNAUTHORIZED
        )
        assert self._refresh().status_code == status.HTTP_401_UNAUTHORIZED

    def test_role_checks_company_and_admin_403(self):
        for user in (self.company_user, self.admin_user):
            self._auth(user)
            assert self._get_cached().status_code == status.HTTP_403_FORBIDDEN
            assert self._set_username("octocat").status_code == status.HTTP_403_FORBIDDEN
            assert self._refresh().status_code == status.HTTP_403_FORBIDDEN

    def test_student_b_sees_only_own_github_data(self, monkeypatch):
        self._populate_snapshot(monkeypatch)
        self._forbid_github(monkeypatch)
        self._auth(self.student_user2)

        response = self._get_cached()

        assert response.status_code == status.HTTP_200_OK
        assert response.data["username"] == ""
        assert response.data["repos"] == []

    # ------------------------------------------------------------------
    # Candidate endpoint
    # ------------------------------------------------------------------

    def _create_application(self):
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Internship",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
        )
        return Application.objects.create(
            student=self.student_user, offer=offer, status="RECEIVED"
        )

    def test_candidate_includes_cached_github_data(self, monkeypatch):
        self._populate_snapshot(monkeypatch)
        application = self._create_application()
        # The candidate endpoint must never call GitHub.
        self._forbid_github(monkeypatch)

        self._auth(self.company_user)
        response = self.client.get(
            f"/api/v1/applications/{application.id}/candidate"
        )

        assert response.status_code == status.HTTP_200_OK
        github = response.data["github"]
        assert github is not None
        assert github["username"] == "octocat"
        assert github["top_languages"] == EXPECTED_TOP_LANGUAGES
        assert len(github["repos"]) == len(RAW_REPOS)
        assert github["fetched_at"] is not None

    def test_candidate_github_is_null_without_snapshot(self, monkeypatch):
        self._forbid_github(monkeypatch)
        application = self._create_application()

        self._auth(self.company_user)
        response = self.client.get(
            f"/api/v1/applications/{application.id}/candidate"
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.data["github"] is None
