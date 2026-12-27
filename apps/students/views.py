"""Student views for DZ-StageTrack.

Views for students app.
"""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.students.permissions import IsCVItemOwner, IsStudentProfileOwner
from apps.students.serializers import (
    CVEducationCreateSerializer,
    CVEducationSerializer,
    CVEducationUpdateSerializer,
    CVExperienceCreateSerializer,
    CVExperienceSerializer,
    CVExperienceUpdateSerializer,
    CVLanguageCreateSerializer,
    CVLanguageSerializer,
    CVLanguageUpdateSerializer,
    CVProjectCreateSerializer,
    CVProjectSerializer,
    CVProjectUpdateSerializer,
    StudentProfileSerializer,
    StudentProfileUpdateSerializer,
    StudentSkillListSerializer,
)
from apps.students.services import (
    CVEducationService,
    CVExperienceService,
    CVLanguageService,
    CVProjectService,
    StudentProfileService,
    StudentSkillService,
)


class StudentProfileView(APIView):
    """Get or update current student's profile.

    GET /api/v1/students/me
    PATCH /api/v1/students/me
    """

    permission_classes = [IsStudentProfileOwner]

    @extend_schema(
        summary="Get my student profile",
        description=(
            "Get the current student's profile with university, "
            "specialty, and skills."
        ),
        responses={
            200: StudentProfileSerializer,
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
        },
        tags=["Students - Profile"],
    )
    def get(self, request):
        """Get current student's profile."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))
        serializer = StudentProfileSerializer(profile)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Update my student profile",
        description=(
            "Update the current student's profile. Use university_id "
            "and specialty_id for relations."
        ),
        request=StudentProfileUpdateSerializer,
        responses={
            200: StudentProfileSerializer,
            400: {"description": "Validation error"},
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
            409: {"description": "University or specialty not found"},
        },
        tags=["Students - Profile"],
    )
    def patch(self, request):
        """Update current student's profile."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))

        serializer = StudentProfileUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        try:
            profile = StudentProfileService.update_profile(
                profile, **serializer.validated_data
            )
        except Exception as e:
            # Re-raise domain exceptions
            raise e

        response_serializer = StudentProfileSerializer(profile)
        return Response(response_serializer.data, status=status.HTTP_200_OK)


class StudentSkillsView(APIView):
    """Get or replace current student's skills.

    GET /api/v1/students/me/skills
    PUT /api/v1/students/me/skills
    """

    permission_classes = [IsStudentProfileOwner]

    @extend_schema(
        summary="Get my skills",
        description="Get the current student's skills.",
        responses={
            200: StudentSkillListSerializer,
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
        },
        tags=["Students - Skills"],
    )
    def get(self, request):
        """Get current student's skills."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))
        skills = StudentSkillService.get_skills(profile)
        from apps.catalog.serializers import SkillSerializer

        serializer = SkillSerializer(skills, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Replace my skills",
        description=(
            "Replace the current student's entire skill list. "
            'Takes {"skill_ids": [...]} and replaces atomically. '
            "Unknown IDs return 400 with no changes. Duplicate IDs are ignored."
        ),
        request=StudentSkillListSerializer,
        responses={
            200: StudentSkillListSerializer,
            400: {"description": "Validation error (unknown skill IDs)"},
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
        },
        tags=["Students - Skills"],
    )
    def put(self, request):
        """Replace current student's skills."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))

        serializer = StudentSkillListSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            skills = StudentSkillService.replace_skills(
                profile, serializer.validated_data["skill_ids"]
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

        from apps.catalog.serializers import SkillSerializer

        response_serializer = SkillSerializer(skills, many=True)
        return Response(response_serializer.data, status=status.HTTP_200_OK)


class CVEducationListCreateView(APIView):
    """List or create education entries.

    GET /api/v1/students/me/cv/educations
    POST /api/v1/students/me/cv/educations
    """

    permission_classes = [IsStudentProfileOwner]

    @extend_schema(
        summary="List my educations",
        description="List all education entries for the current student.",
        responses={
            200: CVEducationSerializer(many=True),
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
        },
        tags=["Students - CV Education"],
    )
    def get(self, request):
        """List current student's educations."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))
        educations = CVEducationService.list_educations(profile)
        serializer = CVEducationSerializer(educations, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Create education",
        description="Create a new education entry for the current student.",
        request=CVEducationCreateSerializer,
        responses={
            201: CVEducationSerializer,
            400: {"description": "Validation error (end_date before start_date)"},
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
        },
        tags=["Students - CV Education"],
    )
    def post(self, request):
        """Create a new education entry."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))

        serializer = CVEducationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            education = CVEducationService.create_education(
                profile, **serializer.validated_data
            )
        except Exception as e:
            raise e

        response_serializer = CVEducationSerializer(education)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class CVEducationDetailView(APIView):
    """Retrieve, update or delete an education entry.

    GET /api/v1/students/me/cv/educations/{id}
    PATCH /api/v1/students/me/cv/educations/{id}
    DELETE /api/v1/students/me/cv/educations/{id}
    """

    permission_classes = [IsCVItemOwner]

    @extend_schema(
        summary="Get education",
        description="Retrieve an education entry by ID.",
        responses={
            200: CVEducationSerializer,
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
            404: {"description": "Education not found"},
        },
        tags=["Students - CV Education"],
    )
    def get(self, request, education_id):
        """Get an education entry by ID."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))

        education = CVEducationService.get_education(profile, education_id)
        if not education:
            return Response(
                {
                    "error": {
                        "code": "not_found",
                        "message": "Education not found.",
                        "details": {},
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = CVEducationSerializer(education)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Update education",
        description="Update an education entry.",
        request=CVEducationUpdateSerializer,
        responses={
            200: CVEducationSerializer,
            400: {"description": "Validation error (end_date before start_date)"},
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
            404: {"description": "Education not found"},
        },
        tags=["Students - CV Education"],
    )
    def patch(self, request, education_id):
        """Update an education entry."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))

        serializer = CVEducationUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        try:
            education = CVEducationService.update_education(
                profile, education_id, **serializer.validated_data
            )
        except Exception as e:
            raise e

        if not education:
            return Response(
                {
                    "error": {
                        "code": "not_found",
                        "message": "Education not found.",
                        "details": {},
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        response_serializer = CVEducationSerializer(education)
        return Response(response_serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Delete education",
        description="Delete an education entry.",
        responses={
            204: {"description": "Education deleted"},
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
            404: {"description": "Education not found"},
        },
        tags=["Students - CV Education"],
    )
    def delete(self, request, education_id):
        """Delete an education entry."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))

        deleted = CVEducationService.delete_education(profile, education_id)
        if not deleted:
            return Response(
                {
                    "error": {
                        "code": "not_found",
                        "message": "Education not found.",
                        "details": {},
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(status=status.HTTP_204_NO_CONTENT)


class CVExperienceListCreateView(APIView):
    """List or create experience entries.

    GET /api/v1/students/me/cv/experiences
    POST /api/v1/students/me/cv/experiences
    """

    permission_classes = [IsStudentProfileOwner]

    @extend_schema(
        summary="List my experiences",
        description="List all experience entries for the current student.",
        responses={
            200: CVExperienceSerializer(many=True),
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
        },
        tags=["Students - CV Experience"],
    )
    def get(self, request):
        """List current student's experiences."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))
        experiences = CVExperienceService.list_experiences(profile)
        serializer = CVExperienceSerializer(experiences, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Create experience",
        description="Create a new experience entry for the current student.",
        request=CVExperienceCreateSerializer,
        responses={
            201: CVExperienceSerializer,
            400: {"description": "Validation error (end_date before start_date)"},
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
        },
        tags=["Students - CV Experience"],
    )
    def post(self, request):
        """Create a new experience entry."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))

        serializer = CVExperienceCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            experience = CVExperienceService.create_experience(
                profile, **serializer.validated_data
            )
        except Exception as e:
            raise e

        response_serializer = CVExperienceSerializer(experience)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class CVExperienceDetailView(APIView):
    """Retrieve, update or delete an experience entry.

    GET /api/v1/students/me/cv/experiences/{id}
    PATCH /api/v1/students/me/cv/experiences/{id}
    DELETE /api/v1/students/me/cv/experiences/{id}
    """

    permission_classes = [IsCVItemOwner]

    @extend_schema(
        summary="Get experience",
        description="Retrieve an experience entry by ID.",
        responses={
            200: CVExperienceSerializer,
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
            404: {"description": "Experience not found"},
        },
        tags=["Students - CV Experience"],
    )
    def get(self, request, experience_id):
        """Get an experience entry by ID."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))

        experience = CVExperienceService.get_experience(profile, experience_id)
        if not experience:
            return Response(
                {
                    "error": {
                        "code": "not_found",
                        "message": "Experience not found.",
                        "details": {},
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = CVExperienceSerializer(experience)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Update experience",
        description="Update an experience entry.",
        request=CVExperienceUpdateSerializer,
        responses={
            200: CVExperienceSerializer,
            400: {"description": "Validation error (end_date before start_date)"},
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
            404: {"description": "Experience not found"},
        },
        tags=["Students - CV Experience"],
    )
    def patch(self, request, experience_id):
        """Update an experience entry."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))

        serializer = CVExperienceUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        try:
            experience = CVExperienceService.update_experience(
                profile, experience_id, **serializer.validated_data
            )
        except Exception as e:
            raise e

        if not experience:
            return Response(
                {
                    "error": {
                        "code": "not_found",
                        "message": "Experience not found.",
                        "details": {},
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        response_serializer = CVExperienceSerializer(experience)
        return Response(response_serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Delete experience",
        description="Delete an experience entry.",
        responses={
            204: {"description": "Experience deleted"},
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
            404: {"description": "Experience not found"},
        },
        tags=["Students - CV Experience"],
    )
    def delete(self, request, experience_id):
        """Delete an experience entry."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))

        deleted = CVExperienceService.delete_experience(profile, experience_id)
        if not deleted:
            return Response(
                {
                    "error": {
                        "code": "not_found",
                        "message": "Experience not found.",
                        "details": {},
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(status=status.HTTP_204_NO_CONTENT)


class CVProjectListCreateView(APIView):
    """List or create project entries.

    GET /api/v1/students/me/cv/projects
    POST /api/v1/students/me/cv/projects
    """

    permission_classes = [IsStudentProfileOwner]

    @extend_schema(
        summary="List my projects",
        description="List all project entries for the current student.",
        responses={
            200: CVProjectSerializer(many=True),
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
        },
        tags=["Students - CV Projects"],
    )
    def get(self, request):
        """List current student's projects."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))
        projects = CVProjectService.list_projects(profile)
        serializer = CVProjectSerializer(projects, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Create project",
        description="Create a new project entry for the current student.",
        request=CVProjectCreateSerializer,
        responses={
            201: CVProjectSerializer,
            400: {"description": "Validation error"},
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
        },
        tags=["Students - CV Projects"],
    )
    def post(self, request):
        """Create a new project entry."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))

        serializer = CVProjectCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        project = CVProjectService.create_project(profile, **serializer.validated_data)

        response_serializer = CVProjectSerializer(project)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class CVProjectDetailView(APIView):
    """Retrieve, update or delete a project entry.

    GET /api/v1/students/me/cv/projects/{id}
    PATCH /api/v1/students/me/cv/projects/{id}
    DELETE /api/v1/students/me/cv/projects/{id}
    """

    permission_classes = [IsCVItemOwner]

    @extend_schema(
        summary="Get project",
        description="Retrieve a project entry by ID.",
        responses={
            200: CVProjectSerializer,
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
            404: {"description": "Project not found"},
        },
        tags=["Students - CV Projects"],
    )
    def get(self, request, project_id):
        """Get a project entry by ID."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))

        project = CVProjectService.get_project(profile, project_id)
        if not project:
            return Response(
                {
                    "error": {
                        "code": "not_found",
                        "message": "Project not found.",
                        "details": {},
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = CVProjectSerializer(project)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Update project",
        description="Update a project entry.",
        request=CVProjectUpdateSerializer,
        responses={
            200: CVProjectSerializer,
            400: {"description": "Validation error"},
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
            404: {"description": "Project not found"},
        },
        tags=["Students - CV Projects"],
    )
    def patch(self, request, project_id):
        """Update a project entry."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))

        serializer = CVProjectUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        project = CVProjectService.update_project(
            profile, project_id, **serializer.validated_data
        )

        if not project:
            return Response(
                {
                    "error": {
                        "code": "not_found",
                        "message": "Project not found.",
                        "details": {},
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        response_serializer = CVProjectSerializer(project)
        return Response(response_serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Delete project",
        description="Delete a project entry.",
        responses={
            204: {"description": "Project deleted"},
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
            404: {"description": "Project not found"},
        },
        tags=["Students - CV Projects"],
    )
    def delete(self, request, project_id):
        """Delete a project entry."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))

        deleted = CVProjectService.delete_project(profile, project_id)
        if not deleted:
            return Response(
                {
                    "error": {
                        "code": "not_found",
                        "message": "Project not found.",
                        "details": {},
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(status=status.HTTP_204_NO_CONTENT)


class CVLanguageListCreateView(APIView):
    """List or create language entries.

    GET /api/v1/students/me/cv/languages
    POST /api/v1/students/me/cv/languages
    """

    permission_classes = [IsStudentProfileOwner]

    @extend_schema(
        summary="List my languages",
        description="List all language entries for the current student.",
        responses={
            200: CVLanguageSerializer(many=True),
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
        },
        tags=["Students - CV Languages"],
    )
    def get(self, request):
        """List current student's languages."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))
        languages = CVLanguageService.list_languages(profile)
        serializer = CVLanguageSerializer(languages, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Create language",
        description="Create a new language entry for the current student.",
        request=CVLanguageCreateSerializer,
        responses={
            201: CVLanguageSerializer,
            400: {"description": "Validation error"},
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
            409: {"description": "Language already exists for this student"},
        },
        tags=["Students - CV Languages"],
    )
    def post(self, request):
        """Create a new language entry."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))

        serializer = CVLanguageCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            language = CVLanguageService.create_language(
                profile, **serializer.validated_data
            )
        except Exception as e:
            raise e

        response_serializer = CVLanguageSerializer(language)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class CVLanguageDetailView(APIView):
    """Retrieve, update or delete a language entry.

    GET /api/v1/students/me/cv/languages/{id}
    PATCH /api/v1/students/me/cv/languages/{id}
    DELETE /api/v1/students/me/cv/languages/{id}
    """

    permission_classes = [IsCVItemOwner]

    @extend_schema(
        summary="Get language",
        description="Retrieve a language entry by ID.",
        responses={
            200: CVLanguageSerializer,
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
            404: {"description": "Language not found"},
        },
        tags=["Students - CV Languages"],
    )
    def get(self, request, language_id):
        """Get a language entry by ID."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))

        language = CVLanguageService.get_language(profile, language_id)
        if not language:
            return Response(
                {
                    "error": {
                        "code": "not_found",
                        "message": "Language not found.",
                        "details": {},
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = CVLanguageSerializer(language)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Update language",
        description="Update a language entry.",
        request=CVLanguageUpdateSerializer,
        responses={
            200: CVLanguageSerializer,
            400: {"description": "Validation error"},
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
            404: {"description": "Language not found"},
            409: {"description": "Language name already exists for this student"},
        },
        tags=["Students - CV Languages"],
    )
    def patch(self, request, language_id):
        """Update a language entry."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))

        serializer = CVLanguageUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        try:
            language = CVLanguageService.update_language(
                profile, language_id, **serializer.validated_data
            )
        except Exception as e:
            raise e

        if not language:
            return Response(
                {
                    "error": {
                        "code": "not_found",
                        "message": "Language not found.",
                        "details": {},
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        response_serializer = CVLanguageSerializer(language)
        return Response(response_serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Delete language",
        description="Delete a language entry.",
        responses={
            204: {"description": "Language deleted"},
            401: {"description": "Authentication required"},
            403: {"description": "Student access required"},
            404: {"description": "Language not found"},
        },
        tags=["Students - CV Languages"],
    )
    def delete(self, request, language_id):
        """Delete a language entry."""
        profile = StudentProfileService.get_or_create_profile(str(request.user.id))

        deleted = CVLanguageService.delete_language(profile, language_id)
        if not deleted:
            return Response(
                {
                    "error": {
                        "code": "not_found",
                        "message": "Language not found.",
                        "details": {},
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(status=status.HTTP_204_NO_CONTENT)
