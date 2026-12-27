"""Offer views for DZ-StageTrack.
Views for offers app.
"""

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import UserRole
from apps.companies.models import CompanyProfile
from apps.core.exceptions import BusinessRuleViolation, InvalidTransition
from apps.offers.permissions import (
    IsCompany,
    IsCompanyOwner,
    IsStudent,
    IsStudentOrCompanyOwner,
)
from apps.offers.repositories import InternshipOfferRepository, OfferAllowedUniversityRepository, OfferSkillRepository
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


class StandardResultsSetPagination(PageNumberPagination):
    """Standard pagination for offer lists."""

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class OfferListCreateView(APIView):
    """List offers for students or create offer for companies."""

    pagination_class = StandardResultsSetPagination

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
            "Paginated, newest first."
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

        # Get student's skill IDs once
        student_skill_ids = InternshipOfferService.get_student_skill_ids(student_profile)

        queryset = InternshipOfferService.list_for_student(
            student_profile=student_profile,
            type_filter=type_filter,
            wilaya_filter=wilaya_filter,
            is_remote_filter=is_remote_filter,
            search=search,
            skill_ids=skill_ids,
        )

        # Add match_score to each offer
        offers_with_score = []
        for offer in queryset:
            score = InternshipOfferService.get_match_score(student_skill_ids, offer)
            offer_with_score = offer.__dict__.copy()
            offer_with_score['match_score'] = score
            offers_with_score.append(offer_with_score)

        # Pagination
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(offers_with_score, request)
        if page is not None:
            serializer = StudentOfferListSerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)

        serializer = StudentOfferListSerializer(offers_with_score, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def paginate_queryset(self, queryset, request):
        """Simple pagination."""
        from rest_framework.pagination import PageNumberPagination

        paginator = PageNumberPagination()
        paginator.page_size = 20
        return paginator.paginate_queryset(queryset, request)

    def get_paginated_response(self, data):
        from rest_framework.pagination import PageNumberPagination

        paginator = PageNumberPagination()
        paginator.page_size = 20
        return paginator.get_paginated_response(data)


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
            return Response(
                {
                    "error": {
                        "code": "not_found",
                        "message": "Offer not found.",
                        "details": {},
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        if request.user.role == UserRole.COMPANY:
            serializer = InternshipOfferDetailSerializer(offer)
        else:
            serializer = StudentOfferListSerializer(offer)
        return Response(serializer.data, status=status.HTTP_200_OK)


class CompanyOfferListView(APIView):
    """List company's own offers."""

    permission_classes = [IsCompany]
    pagination_class = StandardResultsSetPagination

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
        company = CompanyProfile.objects.get(user=request.user)
        status_filter = request.query_params.get("status")

        queryset = InternshipOfferService.list_for_company(company, status_filter)

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)
        if page is not None:
            serializer = CompanyOfferListSerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)

        serializer = CompanyOfferListSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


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
        company = CompanyProfile.objects.get(user=request.user)
        offer = InternshipOfferRepository.get_by_id_for_company(offer_id, company)
        if not offer:
            return Response(
                {
                    "error": {
                        "code": "not_found",
                        "message": "Offer not found.",
                        "details": {},
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = InternshipOfferDetailSerializer(offer)
        return Response(serializer.data, status=status.HTTP_200_OK)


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
        company = CompanyProfile.objects.get(user=request.user)
        offer = InternshipOfferRepository.get_by_id_for_company(offer_id, company)
        if not offer:
            return Response(
                {
                    "error": {
                        "code": "not_found",
                        "message": "Offer not found.",
                        "details": {},
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            offer = InternshipOfferService.publish_offer(offer)
        except InvalidTransition as e:
            return Response(
                {
                    "error": {
                        "code": e.code,
                        "message": e.detail,
                        "details": e.details,
                    }
                },
                status=e.status_code,
            )
        except BusinessRuleViolation as e:
            return Response(
                {
                    "error": {
                        "code": e.code,
                        "message": e.detail,
                        "details": e.details,
                    }
                },
                status=e.status_code,
            )

        offer = InternshipOfferRepository.get_by_id_for_company(offer_id, company)
        serializer = InternshipOfferDetailSerializer(offer)
        return Response(serializer.data, status=status.HTTP_200_OK)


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
        company = CompanyProfile.objects.get(user=request.user)
        offer = InternshipOfferRepository.get_by_id_for_company(offer_id, company)
        if not offer:
            return Response(
                {
                    "error": {
                        "code": "not_found",
                        "message": "Offer not found.",
                        "details": {},
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            offer = InternshipOfferService.close_offer(offer)
        except InvalidTransition as e:
            return Response(
                {
                    "error": {
                        "code": e.code,
                        "message": e.detail,
                        "details": e.details,
                    }
                },
                status=e.status_code,
            )

        offer = InternshipOfferRepository.get_by_id_for_company(offer_id, company)
        serializer = InternshipOfferDetailSerializer(offer)
        return Response(serializer.data, status=status.HTTP_200_OK)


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
        company = CompanyProfile.objects.get(user=request.user)
        offer = InternshipOfferRepository.get_by_id_for_company(offer_id, company)
        if not offer:
            return Response(
                {
                    "error": {
                        "code": "not_found",
                        "message": "Offer not found.",
                        "details": {},
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            offer = InternshipOfferService.publish_offer(offer)
        except InvalidTransition as e:
            return Response(
                {
                    "error": {
                        "code": e.code,
                        "message": e.detail,
                        "details": e.details,
                    }
                },
                status=e.status_code,
            )
        except BusinessRuleViolation as e:
            return Response(
                {
                    "error": {
                        "code": e.code,
                        "message": e.detail,
                        "details": e.details,
                    }
                },
                status=e.status_code,
            )

        offer = InternshipOfferRepository.get_by_id_for_company(offer_id, company)
        serializer = InternshipOfferDetailSerializer(offer)
        return Response(serializer.data, status=status.HTTP_200_OK)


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
        company = CompanyProfile.objects.get(user=request.user)
        offer = InternshipOfferRepository.get_by_id_for_company(offer_id, company)
        if not offer:
            return Response(
                {
                    "error": {
                        "code": "not_found",
                        "message": "Offer not found.",
                        "details": {},
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            offer = InternshipOfferService.close_offer(offer)
        except InvalidTransition as e:
            return Response(
                {
                    "error": {
                        "code": e.code,
                        "message": e.detail,
                        "details": e.details,
                    }
                },
                status=e.status_code,
            )

        offer = InternshipOfferRepository.get_by_id_for_company(offer_id, company)
        serializer = InternshipOfferDetailSerializer(offer)
        return Response(serializer.data, status=status.HTTP_200_OK)