"""Offer views for DZ-StageTrack.
Views for offers app.
"""

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from django.db import transaction

from apps.accounts.models import UserRole
from apps.companies.models import CompanyProfile
from apps.core.exceptions import ValidationError
from apps.core.pagination import StandardPagination
from apps.offers.permissions import (
    IsCompany,
    IsCompanyOwner,
    IsStudent,
    IsStudentOrCompanyOwner,
)
from apps.offers.repositories import InternshipOfferRepository
from apps.offers.serializers import (
    CompanyOfferListSerializer,
    InternshipOfferCloseSerializer,
    InternshipOfferCreateSerializer,
    InternshipOfferDetailSerializer,
    InternshipOfferPublishSerializer,
    InternshipOfferUpdateSerializer,
    StudentOfferListSerializer,
)
from apps.offers.services import InternshipOfferService
from apps.students.models import StudentProfile
from apps.matching.services import MatchingService


def _get_company(user) -> CompanyProfile:
    """Get the CompanyProfile for the given user."""
    return CompanyProfile.objects.get(user=user)


def _create_offer_from_request(request) -> Response:
    """Create an offer for the requesting company.

    Shared by OfferListCreateView.post and CompanyOfferListView.post.
    """
    serializer = InternshipOfferCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    company = _get_company(request.user)
    fields = {
        key: value
        for key, value in data.items()
        if key not in ("skill_ids", "university_ids")
    }

    try:
        with transaction.atomic():
            offer = InternshipOfferService.create_offer(company, **fields)
            if data.get("skill_ids") is not None:
                InternshipOfferService.update_offer(offer, skill_ids=data["skill_ids"])
            if data.get("university_ids") is not None:
                InternshipOfferService.update_offer(
                    offer, university_ids=data["university_ids"]
                )
    except ValueError as e:
        raise ValidationError(str(e)) from e

    response_serializer = InternshipOfferDetailSerializer(offer)
    return Response(response_serializer.data, status=status.HTTP_201_CREATED)


def _get_not_found_response(message: str):
    """Build the standard 404 response used by offer views."""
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


class OfferListCreateView(APIView):
    """List offers for students or create offer for companies.

    GET  /offers            -> list offers visible to the student
    POST /offers            -> create an offer (company only)
    """

    def get_permissions(self):
        if self.request.method == "GET":
            return [IsStudent()]
        return [IsCompany()]

    @extend_schema(
        summary="List offers (student view)",
        description=(
            "List published, non-expired offers visible to the student. "
            "Filters: type (STAGE|PFE), wilaya, is_remote, "
            "search (title/description/company), "
            "skills (comma-separated skill IDs). "
            "Only PUBLISHED offers with deadline >= today are shown. "
            "Restricted offers only visible if student's university "
            "is in allowed list. "
            "Paginated, newest first. Each offer includes its match_score."
        ),
        parameters=[
            OpenApiParameter(
                name="type",
                description="Filter by type (STAGE or PFE)",
                type=str,
                enum=["STAGE", "PFE"],
            ),
            OpenApiParameter(
                name="wilaya",
                description="Filter by wilaya",
                type=str,
            ),
            OpenApiParameter(
                name="is_remote",
                description="Filter by remote",
                type=bool,
            ),
            OpenApiParameter(
                name="search",
                description="Search in title, description, company name",
                type=str,
            ),
            OpenApiParameter(
                name="skills",
                description="Comma-separated skill IDs (matches any)",
                type=str,
            ),
        ],
        responses={
            200: StudentOfferListSerializer(many=True),
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
        },
        tags=["Offers - Student"],
    )
    def get(self, request):
        """List offers for student."""
        student_profile = StudentProfile.objects.get(user=request.user)

        # Parse query params
        type_filter = request.query_params.get("type")
        wilaya_filter = request.query_params.get("wilaya")
        is_remote_filter = request.query_params.get("is_remote")
        if is_remote_filter is not None:
            is_remote_filter = is_remote_filter.lower() == "true"
        search = request.query_params.get("search")
        skills = request.query_params.get("skills")
        skill_ids = [s.strip() for s in skills.split(",")] if skills else None

        # Fetch the student's skill IDs once per request
        student_skill_ids = MatchingService.get_student_skill_ids(student_profile)

        queryset = InternshipOfferService.list_for_student(
            student_profile=student_profile,
            type_filter=type_filter,
            wilaya_filter=wilaya_filter,
            is_remote_filter=is_remote_filter,
            search=search,
            skill_ids=skill_ids,
        )

        # Paginate first, then set match_score on the current page's
        # model instances only.
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request)
        items = page if page is not None else list(queryset)

        for offer in items:
            offer.match_score = MatchingService.get_match_score(
                student_skill_ids, offer
            )

        serializer = StudentOfferListSerializer(items, many=True)
        if page is None:
            return Response(serializer.data, status=status.HTTP_200_OK)
        return paginator.get_paginated_response(serializer.data)

    @extend_schema(
        summary="Create offer",
        description="Create a new offer for the authenticated company.",
        request=InternshipOfferCreateSerializer,
        responses={
            201: InternshipOfferDetailSerializer,
            400: {"description": "Validation error"},
            401: {"description": "Authentication required"},
            403: {"description": "Company access required"},
        },
        tags=["Offers - Company"],
    )
    def post(self, request):
        """Create a new offer (company only)."""
        return _create_offer_from_request(request)


class OfferDetailView(APIView):
    """Retrieve an offer (student or owning company)."""

    permission_classes = [IsStudentOrCompanyOwner]

    @extend_schema(
        summary="Get offer detail",
        description=(
            "Get offer detail. Student sees only PUBLISHED, "
            "non-expired, visible offers. "
            "Company sees their own offers regardless of status. "
            "Student view excludes allowed_universities. "
            "Company view includes them."
        ),
        responses={
            200: InternshipOfferDetailSerializer,
            401: {"description": "Authentication required"},
            403: {"description": "Student or owning company access required"},
            404: {"description": "Offer not found or not visible"},
        },
        tags=["Offers - Shared"],
    )
    def get(self, request, offer_id):
        """Get offer detail."""
        offer = InternshipOfferService.get_offer_detail(offer_id, request.user)
        if not offer:
            return _get_not_found_response("Offer not found.")

        if request.user.role == UserRole.COMPANY:
            serializer = InternshipOfferDetailSerializer(offer)
        else:
            # Student: attach the match_score for this single offer.
            student_profile = StudentProfile.objects.get(user=request.user)
            student_skill_ids = MatchingService.get_student_skill_ids(student_profile)
            offer.match_score = MatchingService.get_match_score(
                student_skill_ids, offer
            )
            serializer = StudentOfferListSerializer(offer)
        return Response(serializer.data, status=status.HTTP_200_OK)


class CompanyOfferListView(APIView):
    """List company's own offers (GET) or create an offer (POST)."""

    permission_classes = [IsCompany]

    @extend_schema(
        summary="List my company's offers",
        description=(
            "List all offers for the current company. "
            "Optional status filter (DRAFT, PUBLISHED, CLOSED). "
            "Includes allowed_universities. Paginated, newest first."
        ),
        parameters=[
            OpenApiParameter(
                name="status",
                description="Filter by status",
                type=str,
                enum=["DRAFT", "PUBLISHED", "CLOSED"],
            ),
        ],
        responses={
            200: CompanyOfferListSerializer(many=True),
            401: {"description": "Authentication required"},
            403: {"description": "Company access required"},
        },
        tags=["Offers - Company"],
    )
    def get(self, request):
        """List company's offers."""
        company = _get_company(request.user)
        status_filter = request.query_params.get("status")

        queryset = InternshipOfferService.list_for_company(company, status_filter)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request)
        if page is not None:
            serializer = CompanyOfferListSerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)

        serializer = CompanyOfferListSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Create offer",
        description="Create a new offer for the authenticated company.",
        request=InternshipOfferCreateSerializer,
        responses={
            201: InternshipOfferDetailSerializer,
            400: {"description": "Validation error"},
            401: {"description": "Authentication required"},
            403: {"description": "Company access required"},
        },
        tags=["Offers - Company"],
    )
    def post(self, request):
        """Create a new offer (company only)."""
        return _create_offer_from_request(request)


class CompanyOfferDetailView(APIView):
    """Retrieve, update or delete company's offer."""

    permission_classes = [IsCompany, IsCompanyOwner]

    @extend_schema(
        summary="Get my company's offer",
        description="Get offer detail including allowed_universities.",
        responses={
            200: InternshipOfferDetailSerializer,
            401: {"description": "Authentication required"},
            403: {"description": "Company access required"},
            404: {"description": "Offer not found"},
        },
        tags=["Offers - Company"],
    )
    def get(self, request, offer_id):
        """Get company's offer."""
        company = _get_company(request.user)
        offer = InternshipOfferRepository.get_by_id_for_company(offer_id, company)
        if not offer:
            return _get_not_found_response("Offer not found.")

        serializer = InternshipOfferDetailSerializer(offer)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Update offer",
        description="Update the company's own offer.",
        request=InternshipOfferUpdateSerializer,
        responses={
            200: InternshipOfferDetailSerializer,
            400: {"description": "Validation error"},
            401: {"description": "Authentication required"},
            403: {"description": "Company access required"},
            404: {"description": "Offer not found"},
            409: {"description": "Invalid transition"},
        },
        tags=["Offers - Company"],
    )
    def patch(self, request, offer_id):
        """Update company's offer."""
        company = _get_company(request.user)
        offer = InternshipOfferRepository.get_by_id_for_company(offer_id, company)
        if not offer:
            return _get_not_found_response("Offer not found.")

        serializer = InternshipOfferUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        try:
            offer = InternshipOfferService.update_offer(offer, **serializer.validated_data)
        except ValueError as e:
            raise ValidationError(str(e)) from e

        # Re-fetch so the response reflects the updated skills/universities.
        offer = InternshipOfferRepository.get_by_id_for_company(offer_id, company)
        response_serializer = InternshipOfferDetailSerializer(offer)
        return Response(response_serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Delete offer",
        description="Delete the company's own draft offer.",
        responses={
            204: {"description": "Offer deleted"},
            401: {"description": "Authentication required"},
            403: {"description": "Company access required"},
            404: {"description": "Offer not found"},
            409: {"description": "Invalid transition"},
        },
        tags=["Offers - Company"],
    )
    def delete(self, request, offer_id):
        """Delete company's offer."""
        company = _get_company(request.user)
        offer = InternshipOfferRepository.get_by_id_for_company(offer_id, company)
        if not offer:
            return _get_not_found_response("Offer not found.")

        InternshipOfferService.delete_offer(offer)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CompanyOfferPublishView(APIView):
    """Publish company's offer."""

    permission_classes = [IsCompany, IsCompanyOwner]

    @extend_schema(
        summary="Publish offer",
        description=(
            "Publish a DRAFT offer. Validates: company name set, title, description, "
            "deadline >= today, and at least one allowed university if restricted. "
            "DRAFT -> PUBLISHED only."
        ),
        request=InternshipOfferPublishSerializer,
        responses={
            200: InternshipOfferDetailSerializer,
            401: {"description": "Authentication required"},
            403: {"description": "Company access required"},
            404: {"description": "Offer not found"},
            409: {"description": "Invalid transition (only DRAFT -> PUBLISHED)"},
            422: {"description": "Business rule violation (missing requirements)"},
        },
        tags=["Offers - Company"],
    )
    def post(self, request, offer_id):
        """Publish offer."""
        company = _get_company(request.user)
        offer = InternshipOfferRepository.get_by_id_for_company(offer_id, company)
        if not offer:
            return _get_not_found_response("Offer not found.")

        offer = InternshipOfferService.publish_offer(offer)

        response_serializer = InternshipOfferDetailSerializer(offer)
        return Response(response_serializer.data, status=status.HTTP_200_OK)


class CompanyOfferCloseView(APIView):
    """Close company's offer."""

    permission_classes = [IsCompany, IsCompanyOwner]

    @extend_schema(
        summary="Close offer",
        description="Close a PUBLISHED offer. PUBLISHED -> CLOSED only.",
        request=InternshipOfferCloseSerializer,
        responses={
            200: InternshipOfferDetailSerializer,
            401: {"description": "Authentication required"},
            403: {"description": "Company access required"},
            404: {"description": "Offer not found"},
            409: {"description": "Invalid transition (only PUBLISHED -> CLOSED)"},
        },
        tags=["Offers - Company"],
    )
    def post(self, request, offer_id):
        """Close offer."""
        company = _get_company(request.user)
        offer = InternshipOfferRepository.get_by_id_for_company(offer_id, company)
        if not offer:
            return _get_not_found_response("Offer not found.")

        offer = InternshipOfferService.close_offer(offer)

        response_serializer = InternshipOfferDetailSerializer(offer)
        return Response(response_serializer.data, status=status.HTTP_200_OK)
