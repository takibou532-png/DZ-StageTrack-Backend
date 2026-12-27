"""Company views for DZ-StageTrack.

Views for companies app.
"""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.companies.permissions import IsCompanyProfileOwner
from apps.companies.serializers import (
    CompanyProfileSerializer,
    CompanyProfileUpdateSerializer,
)
from apps.companies.services import CompanyProfileService


class CompanyProfileView(APIView):
    """Get or update current company's profile.

    GET /api/v1/companies/me
    PATCH /api/v1/companies/me
    """

    permission_classes = [IsCompanyProfileOwner]

    @extend_schema(
        summary="Get my company profile",
        description="Get the current company's profile.",
        responses={
            200: CompanyProfileSerializer,
            401: {"description": "Authentication required"},
            403: {"description": "Company access required"},
        },
        tags=["Companies - Profile"],
    )
    def get(self, request):
        """Get current company's profile."""
        profile = CompanyProfileService.get_or_create_profile(str(request.user.id))
        serializer = CompanyProfileSerializer(profile)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Update my company profile",
        description="Update the current company's profile.",
        request=CompanyProfileUpdateSerializer,
        responses={
            200: CompanyProfileSerializer,
            400: {"description": "Validation error"},
            401: {"description": "Authentication required"},
            403: {"description": "Company access required"},
        },
        tags=["Companies - Profile"],
    )
    def patch(self, request):
        """Update current company's profile."""
        profile = CompanyProfileService.get_or_create_profile(str(request.user.id))

        serializer = CompanyProfileUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        profile = CompanyProfileService.update_profile(
            profile, **serializer.validated_data
        )

        response_serializer = CompanyProfileSerializer(profile)
        return Response(response_serializer.data, status=status.HTTP_200_OK)
