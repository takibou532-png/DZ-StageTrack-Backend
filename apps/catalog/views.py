"""Catalog views for DZ-StageTrack.

Views for catalog app.
"""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.permissions import IsAdminOrReadOnly
from apps.catalog.serializers import (
    CatalogImportSerializer,
    SkillCreateSerializer,
    SkillSerializer,
    SkillUpdateSerializer,
    SpecialtySerializer,
    UniversitySerializer,
)
from apps.catalog.services import (
    CatalogImportService,
    SkillService,
)
from apps.core.exceptions import DuplicateEntry
from apps.core.pagination import StandardPagination


class UniversityListView(APIView):
    """List universities with search and filter.

    GET /api/v1/universities?search=&wilaya=
    """

    permission_classes = [IsAdminOrReadOnly]

    @extend_schema(
        summary="List universities",
        description="List all universities with optional search and wilaya filter.",
        parameters=[
            {
                "name": "search",
                "in": "query",
                "description": "Search in name or code",
                "schema": {"type": "string"},
            },
            {
                "name": "wilaya",
                "in": "query",
                "description": "Filter by wilaya",
                "schema": {"type": "string"},
            },
        ],
        responses={
            200: UniversitySerializer(many=True),
            401: {"description": "Authentication required"},
        },
        tags=["Catalog - Universities"],
    )
    def get(self, request):
        """List universities with optional filters."""
        from apps.catalog.repositories import UniversityRepository

        search = request.query_params.get("search")
        wilaya = request.query_params.get("wilaya")

        queryset = UniversityRepository.list(search=search, wilaya=wilaya)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = UniversitySerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class SpecialtyListView(APIView):
    """List specialties with search and filter.

    GET /api/v1/specialties?search=&domain=
    """

    permission_classes = [IsAdminOrReadOnly]

    @extend_schema(
        summary="List specialties",
        description="List all specialties with optional search and domain filter.",
        parameters=[
            {
                "name": "search",
                "in": "query",
                "description": "Search in name or code",
                "schema": {"type": "string"},
            },
            {
                "name": "domain",
                "in": "query",
                "description": "Filter by domain",
                "schema": {"type": "string"},
            },
        ],
        responses={
            200: SpecialtySerializer(many=True),
            401: {"description": "Authentication required"},
        },
        tags=["Catalog - Specialties"],
    )
    def get(self, request):
        """List specialties with optional filters."""
        from apps.catalog.repositories import SpecialtyRepository

        search = request.query_params.get("search")
        domain = request.query_params.get("domain")

        queryset = SpecialtyRepository.list(search=search, domain=domain)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = SpecialtySerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class SkillListView(APIView):
    """List skills with search and filter.

    GET /api/v1/skills?search=&category=
    """

    permission_classes = [IsAdminOrReadOnly]

    @extend_schema(
        summary="List skills",
        description="List all skills with optional search and category filter.",
        parameters=[
            {
                "name": "search",
                "in": "query",
                "description": "Search in name or category",
                "schema": {"type": "string"},
            },
            {
                "name": "category",
                "in": "query",
                "description": "Filter by category",
                "schema": {"type": "string"},
            },
        ],
        responses={
            200: SkillSerializer(many=True),
            401: {"description": "Authentication required"},
        },
        tags=["Catalog - Skills"],
    )
    def get(self, request):
        """List skills with optional filters."""
        from apps.catalog.repositories import SkillRepository

        search = request.query_params.get("search")
        category = request.query_params.get("category")

        queryset = SkillRepository.list(search=search, category=category)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = SkillSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class SkillCreateView(APIView):
    """Create a new skill (admin only).

    POST /api/v1/skills
    """

    permission_classes = [IsAdminOrReadOnly]

    @extend_schema(
        summary="Create skill",
        description="Create a new skill. Admin only.",
        request=SkillCreateSerializer,
        responses={
            201: SkillSerializer,
            400: {"description": "Validation error"},
            401: {"description": "Authentication required"},
            403: {"description": "Admin access required"},
            409: {"description": "Skill already exists"},
        },
        tags=["Catalog - Skills"],
    )
    def post(self, request):
        """Create a new skill."""
        serializer = SkillCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            skill = SkillService.create(
                name=serializer.validated_data["name"],
                category=serializer.validated_data["category"],
                points=serializer.validated_data["points"],
            )
        except DuplicateEntry as e:
            raise e

        response_serializer = SkillSerializer(skill)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class SkillDetailView(APIView):
    """Retrieve, update or delete a skill (admin only for write).

    GET /api/v1/skills/{id}
    PATCH /api/v1/skills/{id}
    DELETE /api/v1/skills/{id}
    """

    permission_classes = [IsAdminOrReadOnly]

    @extend_schema(
        summary="Get skill",
        description="Retrieve a skill by ID.",
        responses={
            200: SkillSerializer,
            401: {"description": "Authentication required"},
            404: {"description": "Skill not found"},
        },
        tags=["Catalog - Skills"],
    )
    def get(self, request, skill_id):
        """Get a skill by ID."""
        from apps.catalog.repositories import SkillRepository

        skill = SkillRepository.get_by_id(skill_id)
        if not skill:
            return Response(
                {
                    "error": {
                        "code": "not_found",
                        "message": "Skill not found.",
                        "details": {},
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = SkillSerializer(skill)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Update skill",
        description="Update a skill. Admin only.",
        request=SkillUpdateSerializer,
        responses={
            200: SkillSerializer,
            400: {"description": "Validation error"},
            401: {"description": "Authentication required"},
            403: {"description": "Admin access required"},
            404: {"description": "Skill not found"},
            409: {"description": "Skill name/slug already exists"},
        },
        tags=["Catalog - Skills"],
    )
    def patch(self, request, skill_id):
        """Update a skill."""
        from apps.catalog.repositories import SkillRepository

        skill = SkillRepository.get_by_id(skill_id)
        if not skill:
            return Response(
                {
                    "error": {
                        "code": "not_found",
                        "message": "Skill not found.",
                        "details": {},
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = SkillUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        try:
            skill = SkillService.update(skill, **serializer.validated_data)
        except DuplicateEntry as e:
            raise e

        response_serializer = SkillSerializer(skill)
        return Response(response_serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Delete skill",
        description="Delete a skill. Admin only.",
        responses={
            204: {"description": "Skill deleted"},
            401: {"description": "Authentication required"},
            403: {"description": "Admin access required"},
            404: {"description": "Skill not found"},
            409: {"description": "Skill is referenced by other records"},
        },
        tags=["Catalog - Skills"],
    )
    def delete(self, request, skill_id):
        """Delete a skill."""
        from django.db.models import ProtectedError

        from apps.catalog.repositories import SkillRepository

        skill = SkillRepository.get_by_id(skill_id)
        if not skill:
            return Response(
                {
                    "error": {
                        "code": "not_found",
                        "message": "Skill not found.",
                        "details": {},
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            SkillService.delete(skill)
        except ProtectedError as e:
            # The exception handler will catch this and return 409 with resource_in_use
            raise e

        return Response(status=status.HTTP_204_NO_CONTENT)


class CatalogImportView(APIView):
    """Import catalog data from CSV/JSON file (admin only).

    POST /api/v1/catalog/import
    """

    permission_classes = [IsAdminOrReadOnly]
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(
        summary="Import catalog data",
        description=(
            "Import universities, specialties, or skills from a CSV or JSON file. "
            "Admin only. Upserts by code (universities/specialties) or slug (skills). "
            "All-or-nothing transaction."
        ),
        request={
            "multipart/form-data": {
                "type": "object",
                "properties": {
                    "type": {
                        "type": "string",
                        "enum": ["universities", "specialties", "skills"],
                        "description": "Type of data to import",
                    },
                    "file": {
                        "type": "string",
                        "format": "binary",
                        "description": "CSV or JSON file (max 1 MB)",
                    },
                },
                "required": ["type", "file"],
            }
        },
        responses={
            200: {
                "type": "object",
                "properties": {
                    "created": {"type": "integer"},
                    "updated": {"type": "integer"},
                    "total": {"type": "integer"},
                },
            },
            400: {
                "description": (
                    "Validation error (file format, duplicate in file, etc.)"
                )
            },
            401: {"description": "Authentication required"},
            403: {"description": "Admin access required"},
            413: {"description": "File too large (max 1 MB)"},
        },
        tags=["Catalog - Import"],
    )
    def post(self, request):
        """Import catalog data."""
        serializer = CatalogImportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        file = serializer.validated_data["file"]
        file_type = serializer.validated_data["type"]

        try:
            file_content = file.read()
            result = CatalogImportService.import_data(
                file_content, file.name, file_type
            )
        except ValueError as e:
            return Response(
                {
                    "error": {
                        "code": "validation_error",
                        "message": str(e),
                        "details": {},
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(result, status=status.HTTP_200_OK)
