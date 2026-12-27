"""Integrations URLs for DZ-StageTrack.

Mounted under /api/v1/students/ so the GitHub endpoints are:
- GET  /students/me/github
- PUT  /students/me/github
- POST /students/me/github/refresh
"""

from django.urls import path

from apps.integrations.views import GitHubProfileView, GitHubRefreshView

urlpatterns = [
    path("me/github", GitHubProfileView.as_view(), name="student-github"),
    path(
        "me/github/refresh",
        GitHubRefreshView.as_view(),
        name="student-github-refresh",
    ),
]
