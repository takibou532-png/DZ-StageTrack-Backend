"""
Core views for DZ-StageTrack.

Provides health check endpoint and other shared views.
"""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthView(APIView):
    """
    Health check endpoint.

    Returns a simple status response to verify the API is running.
    No authentication required. No database queries performed.
    Throttling disabled.
    """

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    @extend_schema(
        summary="Health check",
        description="Returns the health status of the API.",
        responses={
            200: {
                "type": "object",
                "properties": {
                    "status": {"type": "string", "example": "ok"},
                },
            },
        },
        tags=["Health"],
    )
    def get(self, request, *args, **kwargs):
        """
        Return health status.

        Returns:
            Response with status "ok" and HTTP 200
        """
        return Response({"status": "ok"}, status=status.HTTP_200_OK)


# Fix: AllowOnly -> AllowAny (typo in the class definition above)
# Actually, let me fix this properly
