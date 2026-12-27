"""Integrations views for DZ-StageTrack.

Views for the GitHub profile enrichment endpoints.
"""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.integrations.permissions import IsStudent
from apps.integrations.serializers import (
    GitHubSnapshotSerializer,
    GitHubUsernameSerializer,
)
from apps.integrations.services import GitHubService
from apps.students.services import StudentProfileService


class GitHubProfileView(APIView):
    """Get cached GitHub data or set/clear the GitHub username.

    GET /api/v1/students/me/github
    PUT /api/v1/students/me/github
    """

    permission_classes = [IsStudent]

    @extend_schema(
        summary="Get cached GitHub data",
        description=(
            "Return the cached GitHub data for the current student. "
            "Reads the database only and never calls GitHub."
        ),
        responses={
            200: GitHubSnapshotSerializer,
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
        },
        tags=["Integrations - GitHub"],
    )
    def get(self, request):
        """Return cached GitHub data only."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))
        payload = GitHubService.get_cached(profile)
        return Response(
            GitHubSnapshotSerializer(payload).data, status=status.HTTP_200_OK
        )

    @extend_schema(
        summary="Set or clear GitHub username",
        description=(
            "Set the current student's GitHub username, or clear it "
            "with an empty string. The username is validated against "
            "GitHub's format. Changing or clearing it deletes the old "
            "snapshot and resets github_synced_at."
        ),
        request=GitHubUsernameSerializer,
        responses={
            200: GitHubSnapshotSerializer,
            400: {"description": "Invalid GitHub username"},
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
        },
        tags=["Integrations - GitHub"],
    )
    def put(self, request):
        """Set or clear the GitHub username."""
        serializer = GitHubUsernameSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        profile = StudentProfileService.get_or_create_profile(str(request.user.id))
        profile = GitHubService.set_username(
            profile, serializer.validated_data["username"]
        )
        payload = GitHubService.get_cached(profile)
        return Response(
            GitHubSnapshotSerializer(payload).data, status=status.HTTP_200_OK
        )


class GitHubRefreshView(APIView):
    """Refresh the cached GitHub data from GitHub.

    POST /api/v1/students/me/github/refresh
    """

    permission_classes = [IsStudent]

    @extend_schema(
        summary="Refresh GitHub data",
        description=(
            "Fetch the student's GitHub repositories (respecting the "
            "cache TTL). Returns the fresh snapshot, or the old "
            "snapshot with stale=true when GitHub is rate limited or "
            "unavailable. Unknown GitHub users return 404; refreshing "
            "without a username returns 422."
        ),
        request=None,
        responses={
            200: GitHubSnapshotSerializer,
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
            404: {"description": "GitHub user not found"},
            422: {"description": "No GitHub username is set"},
            503: {"description": "GitHub unavailable and no snapshot cached"},
        },
        tags=["Integrations - GitHub"],
    )
    def post(self, request):
        """Refresh the GitHub snapshot."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))
        payload = GitHubService.refresh(profile)
        return Response(
            GitHubSnapshotSerializer(payload).data, status=status.HTTP_200_OK
        )
