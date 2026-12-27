"""Student repositories for DZ-StageTrack.

All ORM queries for students app.
"""

from django.db.models import Prefetch, QuerySet

from apps.catalog.models import Skill
from apps.students.models import (
    CVEducation,
    CVExperience,
    CVLanguage,
    CVProject,
    StudentProfile,
    StudentSkill,
)


class StudentProfileRepository:
    """Repository for StudentProfile model operations."""

    @staticmethod
    def get_queryset() -> QuerySet:
        """Get base queryset with select_related for performance."""
        return StudentProfile.objects.select_related(
            "university", "specialty"
        ).prefetch_related(
            Prefetch(
                "skills",
                queryset=StudentSkill.objects.select_related("skill"),
            ),
            "cv_educations",
            "cv_experiences",
            "cv_projects",
            "cv_languages",
        )

    @staticmethod
    def get_by_user_id(user_id: str) -> StudentProfile | None:
        """Get student profile by user ID."""
        try:
            return StudentProfileRepository.get_queryset().get(user_id=user_id)
        except StudentProfile.DoesNotExist:
            return None

    @staticmethod
    def get_or_create_for_user(user_id: str) -> tuple[StudentProfile, bool]:
        """Get or create student profile for user (safe against duplicates)."""
        return StudentProfile.objects.get_or_create(user_id=user_id)

    @staticmethod
    def update(profile: StudentProfile, **fields) -> StudentProfile:
        """Update student profile fields."""
        for field, value in fields.items():
            setattr(profile, field, value)
        profile.save()
        return profile


class StudentSkillRepository:
    """Repository for StudentSkill model operations."""

    @staticmethod
    def get_queryset(student: StudentProfile) -> QuerySet:
        """Get queryset for student's skills."""
        return StudentSkill.objects.filter(student=student).select_related("skill")

    @staticmethod
    def get_skill_ids(student: StudentProfile) -> list[str]:
        """Get list of skill IDs for a student."""
        return list(
            StudentSkill.objects.filter(student=student).values_list(
                "skill_id", flat=True
            )
        )

    @staticmethod
    def replace_skills(student: StudentProfile, skill_ids: list[str]) -> None:
        """Replace all skills for a student in a single transaction.

        Args:
            student: Student profile
            skill_ids: List of skill UUIDs

        Raises:
            ValueError: If any skill_id is invalid
        """
        from django.db import transaction

        # Validate all skill IDs exist
        existing_skills = set(
            Skill.objects.filter(id__in=skill_ids).values_list("id", flat=True)
        )
        invalid_ids = set(skill_ids) - existing_skills
        if invalid_ids:
            raise ValueError(
                f"Invalid skill IDs: {', '.join(str(uid) for uid in invalid_ids)}"
            )

        with transaction.atomic():
            # Delete existing skills not in new list
            StudentSkill.objects.filter(student=student).exclude(
                skill_id__in=skill_ids
            ).delete()

            # Get current skill IDs
            current_skill_ids = set(
                StudentSkill.objects.filter(student=student).values_list(
                    "skill_id", flat=True
                )
            )

            # Add new skills
            new_skill_ids = set(skill_ids) - current_skill_ids
            for skill_id in new_skill_ids:
                StudentSkill.objects.create(student=student, skill_id=skill_id)

    @staticmethod
    def skill_exists(student: StudentProfile, skill_id: str) -> bool:
        """Check if student has a specific skill."""
        return StudentSkill.objects.filter(student=student, skill_id=skill_id).exists()


class CVEducationRepository:
    """Repository for CVEducation model operations."""

    @staticmethod
    def get_queryset(student: StudentProfile) -> QuerySet:
        """Get queryset for student's educations."""
        return CVEducation.objects.filter(student=student).order_by("-start_date")

    @staticmethod
    def get_by_id(student: StudentProfile, education_id: str) -> CVEducation | None:
        """Get education by ID, ensuring it belongs to the student."""
        try:
            return CVEducation.objects.get(id=education_id, student=student)
        except CVEducation.DoesNotExist:
            return None

    @staticmethod
    def create(student: StudentProfile, **fields) -> CVEducation:
        """Create a new education entry."""
        return CVEducation.objects.create(student=student, **fields)

    @staticmethod
    def update(education: CVEducation, **fields) -> CVEducation:
        """Update education fields."""
        for field, value in fields.items():
            setattr(education, field, value)
        education.save()
        return education

    @staticmethod
    def delete(education: CVEducation) -> None:
        """Delete an education entry."""
        education.delete()


class CVExperienceRepository:
    """Repository for CVExperience model operations."""

    @staticmethod
    def get_queryset(student: StudentProfile) -> QuerySet:
        """Get queryset for student's experiences."""
        return CVExperience.objects.filter(student=student).order_by("-start_date")

    @staticmethod
    def get_by_id(student: StudentProfile, experience_id: str) -> CVExperience | None:
        """Get experience by ID, ensuring it belongs to the student."""
        try:
            return CVExperience.objects.get(id=experience_id, student=student)
        except CVExperience.DoesNotExist:
            return None

    @staticmethod
    def create(student: StudentProfile, **fields) -> CVExperience:
        """Create a new experience entry."""
        return CVExperience.objects.create(student=student, **fields)

    @staticmethod
    def update(experience: CVExperience, **fields) -> CVExperience:
        """Update experience fields."""
        for field, value in fields.items():
            setattr(experience, field, value)
        experience.save()
        return experience

    @staticmethod
    def delete(experience: CVExperience) -> None:
        """Delete an experience entry."""
        experience.delete()


class CVProjectRepository:
    """Repository for CVProject model operations."""

    @staticmethod
    def get_queryset(student: StudentProfile) -> QuerySet:
        """Get queryset for student's projects."""
        return CVProject.objects.filter(student=student).order_by("-created_at")

    @staticmethod
    def get_by_id(student: StudentProfile, project_id: str) -> CVProject | None:
        """Get project by ID, ensuring it belongs to the student."""
        try:
            return CVProject.objects.get(id=project_id, student=student)
        except CVProject.DoesNotExist:
            return None

    @staticmethod
    def create(student: StudentProfile, **fields) -> CVProject:
        """Create a new project entry."""
        return CVProject.objects.create(student=student, **fields)

    @staticmethod
    def update(project: CVProject, **fields) -> CVProject:
        """Update project fields."""
        for field, value in fields.items():
            setattr(project, field, value)
        project.save()
        return project

    @staticmethod
    def delete(project: CVProject) -> None:
        """Delete a project entry."""
        project.delete()


class CVLanguageRepository:
    """Repository for CVLanguage model operations."""

    @staticmethod
    def get_queryset(student: StudentProfile) -> QuerySet:
        """Get queryset for student's languages."""
        return CVLanguage.objects.filter(student=student).order_by("name")

    @staticmethod
    def get_by_id(student: StudentProfile, language_id: str) -> CVLanguage | None:
        """Get language by ID, ensuring it belongs to the student."""
        try:
            return CVLanguage.objects.get(id=language_id, student=student)
        except CVLanguage.DoesNotExist:
            return None

    @staticmethod
    def name_exists(
        student: StudentProfile, name: str, exclude_id: str | None = None
    ) -> bool:
        """Check if language name exists for student (case-insensitive)."""
        queryset = CVLanguage.objects.filter(student=student, name__iexact=name.strip())
        if exclude_id:
            queryset = queryset.exclude(id=exclude_id)
        return queryset.exists()

    @staticmethod
    def create(student: StudentProfile, **fields) -> CVLanguage:
        """Create a new language entry."""
        return CVLanguage.objects.create(student=student, **fields)

    @staticmethod
    def update(language: CVLanguage, **fields) -> CVLanguage:
        """Update language fields."""
        for field, value in fields.items():
            setattr(language, field, value)
        language.save()
        return language

    @staticmethod
    def delete(language: CVLanguage) -> None:
        """Delete a language entry."""
        language.delete()
