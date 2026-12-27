"""Unit tests for student models."""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from apps.accounts.models import User, UserRole
from apps.catalog.models import Skill
from apps.students.models import (
    CVEducation,
    CVExperience,
    CVLanguage,
    CVProject,
    StudentProfile,
    StudentSkill,
)


def create_student_user(email="student@test.com"):
    """Create a student user for testing."""
    return User.objects.create_user(
        email=email, password="pass1234", role=UserRole.STUDENT
    )


@pytest.mark.django_db
class TestStudentProfileModel:
    """Tests for StudentProfile model."""

    def test_create_student_profile(self):
        """Test creating a student profile."""
        user = create_student_user()
        profile = StudentProfile.objects.create(
            user=user,
            first_name="John",
            last_name="Doe",
            level="L3",
            graduation_year=2025,
            phone="0555123456",
            bio="Test bio",
        )
        assert profile.user == user
        assert profile.first_name == "John"
        assert profile.last_name == "Doe"
        assert profile.level == "L3"
        assert profile.graduation_year == 2025
        assert profile.phone == "0555123456"

    def test_student_profile_str(self):
        """Test string representation."""
        user = create_student_user(email="john@example.com")
        profile = StudentProfile.objects.create(
            user=user, first_name="John", last_name="Doe"
        )
        assert str(profile) == "john@example.com - John Doe"

    def test_graduation_year_validators(self):
        """Test graduation year validators."""
        user = create_student_user()
        # Too early
        profile = StudentProfile(user=user, graduation_year=1999)
        with pytest.raises(ValidationError):
            profile.full_clean()
        # Too late
        profile = StudentProfile(user=user, graduation_year=2041)
        with pytest.raises(ValidationError):
            profile.full_clean()
        # Valid
        profile = StudentProfile(user=user, graduation_year=2025)
        profile.full_clean()  # Should not raise

    def test_phone_validator_algerian_format(self):
        """Test Algerian phone number validation."""
        user = create_student_user()
        # Valid formats
        valid_phones = [
            "0555123456",
            "0661122334",
            "0770011223",
            "+213555123456",
            "+213661122334",
        ]
        for phone in valid_phones:
            profile = StudentProfile(user=user, phone=phone)
            profile.full_clean()  # Should not raise

        # Invalid formats
        invalid_phones = ["055512345", "0855123456", "1234567890", "abc"]
        for phone in invalid_phones:
            profile = StudentProfile(user=user, phone=phone)
            with pytest.raises(ValidationError):
                profile.full_clean()


@pytest.mark.django_db
class TestStudentSkillModel:
    """Tests for StudentSkill model."""

    def test_create_student_skill(self):
        """Test creating a student skill."""
        user = create_student_user()
        profile = StudentProfile.objects.create(user=user)
        skill = Skill.objects.create(name="Python", category="Programming", points=80)
        student_skill = StudentSkill.objects.create(student=profile, skill=skill)
        assert student_skill.student == profile
        assert student_skill.skill == skill

    def test_unique_student_skill_constraint(self):
        """Test unique constraint on student-skill pair."""
        user = create_student_user()
        profile = StudentProfile.objects.create(user=user)
        skill = Skill.objects.create(name="Python", category="Programming", points=80)
        StudentSkill.objects.create(student=profile, skill=skill)
        with pytest.raises(IntegrityError):
            StudentSkill.objects.create(student=profile, skill=skill)


@pytest.mark.django_db
class TestCVEducationModel:
    """Tests for CVEducation model."""

    def test_create_education(self):
        """Test creating an education entry."""
        user = create_student_user()
        profile = StudentProfile.objects.create(user=user)
        education = CVEducation.objects.create(
            student=profile,
            institution="University of Algiers",
            degree="Bachelor",
            field="Computer Science",
            start_date="2020-09-01",
            end_date="2023-06-30",
        )
        assert education.institution == "University of Algiers"
        assert education.end_date > education.start_date

    def test_education_date_order_constraint(self):
        """Test end_date cannot be before start_date."""
        user = create_student_user()
        profile = StudentProfile.objects.create(user=user)
        with pytest.raises(IntegrityError):
            CVEducation.objects.create(
                student=profile,
                institution="Test",
                degree="Test",
                field="Test",
                start_date="2023-06-30",
                end_date="2020-09-01",
            )

    def test_education_end_date_null_allowed(self):
        """Test end_date can be null (ongoing)."""
        user = create_student_user()
        profile = StudentProfile.objects.create(user=user)
        education = CVEducation.objects.create(
            student=profile,
            institution="Test",
            degree="Test",
            field="Test",
            start_date="2023-09-01",
            end_date=None,
        )
        assert education.end_date is None


@pytest.mark.django_db
class TestCVExperienceModel:
    """Tests for CVExperience model."""

    def test_create_experience(self):
        """Test creating an experience entry."""
        user = create_student_user()
        profile = StudentProfile.objects.create(user=user)
        experience = CVExperience.objects.create(
            student=profile,
            title="Software Engineer Intern",
            organization="Tech Corp",
            start_date="2023-01-01",
            end_date="2023-06-30",
        )
        assert experience.title == "Software Engineer Intern"

    def test_experience_date_order_constraint(self):
        """Test end_date cannot be before start_date."""
        user = create_student_user()
        profile = StudentProfile.objects.create(user=user)
        with pytest.raises(IntegrityError):
            CVExperience.objects.create(
                student=profile,
                title="Test",
                organization="Test",
                start_date="2023-06-30",
                end_date="2023-01-01",
            )


@pytest.mark.django_db
class TestCVProjectModel:
    """Tests for CVProject model."""

    def test_create_project(self):
        """Test creating a project entry."""
        user = create_student_user()
        profile = StudentProfile.objects.create(user=user)
        project = CVProject.objects.create(
            student=profile,
            title="My Project",
            description="A cool project",
            url="https://github.com/user/project",
        )
        assert project.title == "My Project"
        assert project.url == "https://github.com/user/project"


@pytest.mark.django_db
class TestCVLanguageModel:
    """Tests for CVLanguage model."""

    def test_create_language(self):
        """Test creating a language entry."""
        user = create_student_user()
        profile = StudentProfile.objects.create(user=user)
        language = CVLanguage.objects.create(
            student=profile, name="English", level="B2"
        )
        assert language.name == "English"
        assert language.level == "B2"

    def test_unique_language_per_student_case_insensitive(self):
        """Test unique constraint on student-language name (case-insensitive)."""
        user = create_student_user()
        profile = StudentProfile.objects.create(user=user)
        CVLanguage.objects.create(student=profile, name="English", level="B2")
        with pytest.raises(IntegrityError):
            CVLanguage.objects.create(student=profile, name="english", level="C1")
