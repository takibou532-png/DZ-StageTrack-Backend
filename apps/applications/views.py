"""Applications views for DZ-StageTrack.

Views for applications app.
"""

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.applications.permissions import IsCompany, IsStudent
from apps.applications.repositories import ApplicationRepository
from apps.applications.serializers import (
    ApplicationCreateSerializer,
    ApplicationDetailSerializer,
    ApplicationListSerializer,
    ApplicationStatusUpdateSerializer,
)
from apps.applications.services import (
    ApplicationService,
    get_student_profile,
)
from apps.companies.models import CompanyProfile
from apps.core.pagination import StandardPagination
from apps.offers.repositories import InternshipOfferRepository


def _get_not_found_response(message: str):
    """Build the standard 404 response used by application views."""
    return Response(
        {
            "error": {
                "code": "not_found",
                "message": message,
                "details": {},
            }
        },
        status=status.HTTP_404_NOT_FOUND,
    )


def _get_forbidden_response():
    """Build the standard 403 response used by application views."""
    return Response(
        {
            "error": {
                "code": "forbidden",
                "message": "You do not have access to this resource.",
                "details": {},
            }
        },
        status=status.HTTP_403_FORBIDDEN,
    )


def _get_company(user) -> CompanyProfile:
    """Get the CompanyProfile for the given user."""
    return CompanyProfile.objects.get(user=user)


def _paginate(queryset, request):
    """Paginate a queryset using StandardPagination.

    Returns (paginator_or_None, items).
    """
    paginator = StandardPagination()
    page = paginator.paginate_queryset(queryset, request)
    if page is None:
        return None, list(queryset)
    return paginator, list(page)


class ApplyOfferView(APIView):
    """POST /offers/{id}/apply

    Apply to an offer as the current student.
    """

    permission_classes = [IsStudent]

    @extend_schema(
        summary="Apply to an offer",
        description=(
            "Apply to a published, non-expired offer. "
            "Applies the ordered rules: unknown/DRAFT offer -> 404, "
            "closed/past deadline -> 400, duplicate -> 409, "
            "restricted offer without university access -> 403."
        ),
        parameters=[
            OpenApiParameter(
                name="offer_id",
                type=str,
                description="Offer ID",
                required=True,
            )
        ],
        request=ApplicationCreateSerializer,
        responses={
            201: ApplicationDetailSerializer,
            400: {"description": "Offer not available"},
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
            404: {"description": "Offer not found"},
            409: {"description": "Duplicate application"},
        },
        tags=["Applications"],
    )
    def post(self, request, offer_id):
        """Apply to an offer."""
        student_profile = get_student_profile(request.user)
        if student_profile is None:
            return _get_forbidden_response()

        cover_letter = request.data.get("cover_letter", "")
        application = ApplicationService.apply(
            student_profile, offer_id, cover_letter=cover_letter
        )

        serializer = ApplicationDetailSerializer(application)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class ListMyApplicationsView(APIView):
    """GET /applications/me

    List the current student's applications.
    """

    permission_classes = [IsStudent]

    @extend_schema(
        summary="List my applications",
        description="List the current student's applications.",
        responses={
            200: ApplicationListSerializer(many=True),
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
        },
        tags=["Applications"],
    )
    def get(self, request):
        """List the current student's applications."""
        queryset = ApplicationService.list_for_student(request.user)

        paginator, items = _paginate(queryset, request)
        serializer = ApplicationListSerializer(items, many=True)
        if paginator is not None:
            return paginator.get_paginated_response(serializer.data)
        return Response(serializer.data, status=status.HTTP_200_OK)


class RetrieveApplicationView(APIView):
    """GET /applications/{id}

    Retrieve an application (with history) if the user owns it
    (student) or owns the related offer's company.
    """

    @extend_schema(
        summary="Get application detail",
        description=(
            "Retrieve an application with its status history. "
            "Only the owning student or the company owning the "
            "related offer may access it."
        ),
        responses={
            200: ApplicationDetailSerializer,
            401: {"description": "Authentication required"},
            404: {"description": "Application not found"},
        },
        tags=["Applications"],
    )
    def get(self, request, application_id):
        """Get application detail."""
        application = ApplicationService.get_application_for_user(
            request.user, application_id
        )
        if application is None:
            return _get_not_found_response("Application not found.")

        serializer = ApplicationDetailSerializer(application)
        return Response(serializer.data, status=status.HTTP_200_OK)


class ApplicationCandidateView(APIView):
    """GET /applications/{id}/candidate

    Candidate payload (profile, skills, CV) for the application.
    Access rules are the same as the detail view.
    """

    @extend_schema(
        summary="Get application candidate",
        description=(
            "Get the candidate's profile, skills, and CV for an "
            "accessible application."
        ),
        responses={
            200: {"description": "Candidate data"},
            401: {"description": "Authentication required"},
            404: {"description": "Application not found"},
        },
        tags=["Applications"],
    )
    def get(self, request, application_id):
        """Get candidate data for an accessible application."""
        application = ApplicationService.get_application_for_user(
            request.user, application_id
        )
        if application is None:
            return _get_not_found_response("Application not found.")

        candidate = ApplicationService.get_candidate(application)
        return Response(candidate, status=status.HTTP_200_OK)


class StatusUpdateView(APIView):
    """PATCH /applications/{id}/status

    Update the status of an accessible application (the student
    owner or the company owning the related offer).
    """

    @extend_schema(
        summary="Update application status",
        description=(
            "Transition the application status using the transition "
            "table. Locks the row and writes the history entry in "
            "the same transaction."
        ),
        parameters=[
            OpenApiParameter(
                name="application_id",
                type=str,
                description="Application ID",
                required=True,
            )
        ],
        request=ApplicationStatusUpdateSerializer,
        responses={
            200: ApplicationDetailSerializer,
            400: {"description": "Validation error"},
            401: {"description": "Authentication required"},
            403: {"description": "Not allowed for this application"},
            404: {"description": "Application not found"},
            409: {"description": "Invalid transition"},
        },
        tags=["Applications"],
    )
    def patch(self, request, application_id):
        """Update the application status."""
        application = ApplicationRepository.get_by_id(application_id)
        if application is None:
            return _get_not_found_response("Application not found.")

        if not ApplicationService.can_access(request.user, application):
            return _get_forbidden_response()

        serializer = ApplicationStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        application = ApplicationService.set_status(
            user=request.user,
            application_id=application_id,
            new_status=serializer.validated_data["status"],
            note=serializer.validated_data.get("note", ""),
        )

        response_serializer = ApplicationDetailSerializer(application)
        return Response(response_serializer.data, status=status.HTTP_200_OK)


class CompanyOfferApplicationsView(APIView):
    """GET /companies/me/offers/{id}/applications?status=

    List the applications for one of the current company's offers,
    optionally filtered by status. Highest score first, nulls last.
    """

    permission_classes = [IsCompany]

    @extend_schema(
        summary="List applications for my offer",
        description=(
            "List the applications for one of the current "
            "company's offers, optionally filtered by status. "
            "Ordered by match_score (descending), nulls last."
        ),
        parameters=[
            OpenApiParameter(
                name="offer_id",
                type=str,
                description="Offer ID",
                required=True,
            ),
            OpenApiParameter(
                name="status",
                type=str,
                description="Filter by status",
            ),
        ],
        responses={
            200: ApplicationListSerializer(many=True),
            401: {"description": "Authentication required"},
            403: {"description": "Company access required"},
            404: {"description": "Offer not found"},
        },
        tags=["Applications"],
    )
    def get(self, request, offer_id):
        """List applications for the company's offer."""
        company = _get_company(request.user)
        offer = InternshipOfferRepository.get_by_id_for_company(offer_id, company)
        if offer is None:
            return _get_not_found_response("Offer not found.")

        queryset = ApplicationService.list_for_offer(offer)
        status_filter = request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        paginator, items = _paginate(queryset, request)
        serializer = ApplicationListSerializer(items, many=True)
        if paginator is not None:
            return paginator.get_paginated_response(serializer.data)
        return Response(serializer.data, status=status.HTTP_200_OK)
