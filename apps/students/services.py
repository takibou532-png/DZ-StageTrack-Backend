"""Student services for DZ-StageTrack.

Business logic for students app.
"""

from apps.catalog.models import Skill
from apps.core.exceptions import (
    DuplicateEntry,
    InvalidReference,
    ValidationError,
)
from apps.students.models import (
    CVEducation,
    CVExperience,
    CVLanguage,
    CVProject,
    StudentProfile,
)
from apps.students.repositories import (
    CVEducationRepository,
    CVExperienceRepository,
    CVLanguageRepository,
    CVProjectRepository,
    StudentProfileRepository,
    StudentSkillRepository,
)


class StudentProfileService:
    """Service for StudentProfile operations."""

    @staticmethod
    def get_or_create_profile(user_id: str) -> StudentProfile:
        """Get or create student profile for user."""
        profile, _ = StudentProfileRepository.get_or_create_for_user(user_id)
        return profile

    @staticmethod
    def get_profile(user_id: str) -> StudentProfile | None:
        """Get student profile by user ID."""
        return StudentProfileRepository.get_by_user_id(user_id)

    @staticmethod
    def update_profile(profile: StudentProfile, **fields) -> StudentProfile:
        """Update student profile.

        Args:
            profile: Student profile to update
            **fields: Fields to update (university_id, specialty_id, etc.)

        Returns:
            Updated profile
        """
        # Handle university_id -> university
        if "university_id" in fields:
            from apps.catalog.models import University

            university_id = fields.pop("university_id")
            if university_id:
                try:
                    fields["university"] = University.objects.get(id=university_id)
                except University.DoesNotExist as e:
                    raise InvalidReference(
                        details={"university_id": "University not found."}
                    ) from e
            else:
                fields["university"] = None

        # Handle specialty_id -> specialty
        if "specialty_id" in fields:
            from apps.catalog.models import Specialty

            specialty_id = fields.pop("specialty_id")
            if specialty_id:
                try:
                    fields["specialty"] = Specialty.objects.get(id=specialty_id)
                except Specialty.DoesNotExist as e:
                    raise InvalidReference(
                        details={"specialty_id": "Specialty not found."}
                    ) from e
            else:
                fields["specialty"] = None

        return StudentProfileRepository.update(profile, **fields)


class StudentSkillService:
    """Service for StudentSkill operations."""

    @staticmethod
    def get_skills(profile: StudentProfile) -> list[Skill]:
        """Get student's skills as Skill objects."""
        student_skills = StudentSkillRepository.get_queryset(profile)
        return [ss.skill for ss in student_skills]

    @staticmethod
    def replace_skills(profile: StudentProfile, skill_ids: list[str]) -> list[Skill]:
        """Replace all skills for a student.

        Args:
            profile: Student profile
            skill_ids: List of skill UUIDs

        Returns:
            List of Skill objects

        Raises:
            ValueError: If any skill_id is invalid
        """
        StudentSkillRepository.replace_skills(profile, skill_ids)
        return StudentSkillService.get_skills(profile)


class CVEducationService:
    """Service for CVEducation operations."""

    @staticmethod
    def list_educations(profile: StudentProfile) -> list[CVEducation]:
        """List student's educations."""
        return list(CVEducationRepository.get_queryset(profile))

    @staticmethod
    def create_education(profile: StudentProfile, **fields) -> CVEducation:
        """Create a new education entry."""
        # Validate date order
        start_date = fields.get("start_date")
        end_date = fields.get("end_date")
        if end_date and start_date and end_date < start_date:
            raise ValidationError(
                details={"end_date": "End date cannot be before start date."}
            )
        return CVEducationRepository.create(profile, **fields)

    @staticmethod
    def get_education(profile: StudentProfile, education_id: str) -> CVEducation | None:
        """Get education by ID."""
        return CVEducationRepository.get_by_id(profile, education_id)

    @staticmethod
    def update_education(
        profile: StudentProfile, education_id: str, **fields
    ) -> CVEducation | None:
        """Update education entry."""
        education = CVEducationRepository.get_by_id(profile, education_id)
        if not education:
            return None

        # Validate date order
        start_date = fields.get("start_date", education.start_date)
        end_date = fields.get("end_date", education.end_date)
        if end_date and start_date and end_date < start_date:
            raise ValidationError(
                details={"end_date": "End date cannot be before start date."}
            )

        return CVEducationRepository.update(education, **fields)

    @staticmethod
    def delete_education(profile: StudentProfile, education_id: str) -> bool:
        """Delete education entry."""
        education = CVEducationRepository.get_by_id(profile, education_id)
        if not education:
            return False
        CVEducationRepository.delete(education)
        return True


class CVExperienceService:
    """Service for CVExperience operations."""

    @staticmethod
    def list_experiences(profile: StudentProfile) -> list[CVExperience]:
        """List student's experiences."""
        return list(CVExperienceRepository.get_queryset(profile))

    @staticmethod
    def create_experience(profile: StudentProfile, **fields) -> CVExperience:
        """Create a new experience entry."""
        # Validate date order
        start_date = fields.get("start_date")
        end_date = fields.get("end_date")
        if end_date and start_date and end_date < start_date:
            raise ValidationError(
                details={"end_date": "End date cannot be before start date."}
            )
        return CVExperienceRepository.create(profile, **fields)

    @staticmethod
    def get_experience(
        profile: StudentProfile, experience_id: str
    ) -> CVExperience | None:
        """Get experience by ID."""
        return CVExperienceRepository.get_by_id(profile, experience_id)

    @staticmethod
    def update_experience(
        profile: StudentProfile, experience_id: str, **fields
    ) -> CVExperience | None:
        """Update experience entry."""
        experience = CVExperienceRepository.get_by_id(profile, experience_id)
        if not experience:
            return None

        # Validate date order
        start_date = fields.get("start_date", experience.start_date)
        end_date = fields.get("end_date", experience.end_date)
        if end_date and start_date and end_date < start_date:
            raise ValidationError(
                details={"end_date": "End date cannot be before start date."}
            )

        return CVExperienceRepository.update(experience, **fields)

    @staticmethod
    def delete_experience(profile: StudentProfile, experience_id: str) -> bool:
        """Delete experience entry."""
        experience = CVExperienceRepository.get_by_id(profile, experience_id)
        if not experience:
            return False
        CVExperienceRepository.delete(experience)
        return True


class CVProjectService:
    """Service for CVProject operations."""

    @staticmethod
    def list_projects(profile: StudentProfile) -> list[CVProject]:
        """List student's projects."""
        return list(CVProjectRepository.get_queryset(profile))

    @staticmethod
    def create_project(profile: StudentProfile, **fields) -> CVProject:
        """Create a new project entry."""
        return CVProjectRepository.create(profile, **fields)

    @staticmethod
    def get_project(profile: StudentProfile, project_id: str) -> CVProject | None:
        """Get project by ID."""
        return CVProjectRepository.get_by_id(profile, project_id)

    @staticmethod
    def update_project(
        profile: StudentProfile, project_id: str, **fields
    ) -> CVProject | None:
        """Update project entry."""
        project = CVProjectRepository.get_by_id(profile, project_id)
        if not project:
            return None
        return CVProjectRepository.update(project, **fields)

    @staticmethod
    def delete_project(profile: StudentProfile, project_id: str) -> bool:
        """Delete project entry."""
        project = CVProjectRepository.get_by_id(profile, project_id)
        if not project:
            return False
        CVProjectRepository.delete(project)
        return True


class CVLanguageService:
    """Service for CVLanguage operations."""

    @staticmethod
    def list_languages(profile: StudentProfile) -> list[CVLanguage]:
        """List student's languages."""
        return list(CVLanguageRepository.get_queryset(profile))

    @staticmethod
    def create_language(profile: StudentProfile, **fields) -> CVLanguage:
        """Create a new language entry."""
        name = fields.get("name", "").strip()
        if CVLanguageRepository.name_exists(profile, name):
            raise DuplicateEntry(details={"name": name})
        return CVLanguageRepository.create(profile, **fields)

    @staticmethod
    def get_language(profile: StudentProfile, language_id: str) -> CVLanguage | None:
        """Get language by ID."""
        return CVLanguageRepository.get_by_id(profile, language_id)

    @staticmethod
    def update_language(
        profile: StudentProfile, language_id: str, **fields
    ) -> CVLanguage | None:
        """Update language entry."""
        language = CVLanguageRepository.get_by_id(profile, language_id)
        if not language:
            return None

        if "name" in fields:
            name = fields["name"].strip()
            if CVLanguageRepository.name_exists(profile, name, exclude_id=language_id):
                raise DuplicateEntry(details={"name": name})

        return CVLanguageRepository.update(language, **fields)

    @staticmethod
    def delete_language(profile: StudentProfile, language_id: str) -> bool:
        """Delete language entry."""
        language = CVLanguageRepository.get_by_id(profile, language_id)
        if not language:
            return False
        CVLanguageRepository.delete(language)
        return True
