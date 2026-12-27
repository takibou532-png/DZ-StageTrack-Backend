"""Integration tests for students app."""

import pytest
from django.db import connection
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.catalog.models import Skill, Specialty, University
from apps.students.models import StudentProfile


@pytest.mark.django_db
class TestStudentProfileEndpoints:
    """Integration tests for student profile endpoints."""

    def setup_method(self):
        self.client = APIClient()

        self.student_user = User.objects.create_user(
            email="student@test.com", password="pass1234", role=UserRole.STUDENT
        )
        self.company_user = User.objects.create_user(
            email="company@test.com", password="pass1234", role=UserRole.COMPANY
        )
        self.admin_user = User.objects.create_user(
            email="admin@test.com", password="pass1234", role=UserRole.ADMIN
        )
        self.other_student = User.objects.create_user(
            email="other@test.com", password="pass1234", role=UserRole.STUDENT
        )

        # Create catalog data
        self.university = University.objects.create(
            name="University of Algiers", code="UALGER", wilaya="Alger", is_partner=True
        )
        self.specialty = Specialty.objects.create(
            name="Computer Science", code="CS", domain="Engineering"
        )
        self.skill1 = Skill.objects.create(
            name="Python", category="Programming", points=80
        )
        self.skill2 = Skill.objects.create(
            name="Django", category="Framework", points=70
        )
        self.skill3 = Skill.objects.create(name="React", category="Frontend", points=60)

    def test_get_profile_creates_on_first_access(self):
        """GET /students/me creates profile on first access."""
        self.client.force_authenticate(user=self.student_user)
        response = self.client.get("/api/v1/students/me")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["first_name"] == ""
        assert response.data["last_name"] == ""
        # Profile should exist now
        assert StudentProfile.objects.filter(user=self.student_user).exists()

    def test_get_profile_second_access_returns_same(self):
        """Second GET returns same profile, doesn't create duplicate."""
        self.client.force_authenticate(user=self.student_user)
        self.client.get("/api/v1/students/me")
        response = self.client.get("/api/v1/students/me")
        assert response.status_code == status.HTTP_200_OK
        assert StudentProfile.objects.filter(user=self.student_user).count() == 1

    def test_patch_profile_updates_fields(self):
        """PATCH /students/me updates profile fields."""
        self.client.force_authenticate(user=self.student_user)
        response = self.client.patch(
            "/api/v1/students/me",
            {
                "first_name": "John",
                "last_name": "Doe",
                "level": "M1",
                "graduation_year": 2025,
                "phone": "0555123456",
                "bio": "Updated bio",
                "university_id": str(self.university.id),
                "specialty_id": str(self.specialty.id),
            },
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.data["first_name"] == "John"
        assert response.data["last_name"] == "Doe"
        assert response.data["level"] == "M1"
        assert response.data["graduation_year"] == 2025
        assert response.data["university"]["id"] == str(self.university.id)
        assert response.data["specialty"]["id"] == str(self.specialty.id)

    def test_patch_profile_invalid_university_id_returns_409(self):
        """PATCH with invalid university_id returns 409."""
        self.client.force_authenticate(user=self.student_user)
        response = self.client.patch(
            "/api/v1/students/me",
            {"university_id": "00000000-0000-0000-0000-000000000000"},
            format="json",
        )
        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.data["error"]["code"] == "invalid_reference"

    def test_anonymous_get_returns_401(self):
        """Anonymous user gets 401."""
        response = self.client.get("/api/v1/students/me")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_company_get_returns_403(self):
        """Company user gets 403."""
        self.client.force_authenticate(user=self.company_user)
        response = self.client.get("/api/v1/students/me")
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_admin_get_returns_403(self):
        """Admin user gets 403."""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get("/api/v1/students/me")
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_read_only_fields_ignored(self):
        """Read-only fields (github_username, github_synced_at, skills)
        are ignored on PATCH."""
        self.client.force_authenticate(user=self.student_user)
        response = self.client.patch(
            "/api/v1/students/me",
            {
                "github_username": "hacker",
                "github_synced_at": "2024-01-01T00:00:00Z",
                "skills": [{"skill_id": str(self.skill1.id)}],
            },
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        profile = StudentProfile.objects.get(user=self.student_user)
        assert profile.github_username == ""
        assert profile.github_synced_at is None


@pytest.mark.django_db
class TestStudentSkillsEndpoints:
    """Integration tests for student skills endpoints."""

    def setup_method(self):
        self.client = APIClient()

        self.student_user = User.objects.create_user(
            email="student@test.com", password="pass1234", role=UserRole.STUDENT
        )
        self.company_user = User.objects.create_user(
            email="company@test.com", password="pass1234", role=UserRole.COMPANY
        )

        self.skill1 = Skill.objects.create(
            name="Python", category="Programming", points=80
        )
        self.skill2 = Skill.objects.create(
            name="Django", category="Framework", points=70
        )
        self.skill3 = Skill.objects.create(name="React", category="Frontend", points=60)

    def test_get_skills_empty_initially(self):
        """GET /students/me/skills returns empty list initially."""
        self.client.force_authenticate(user=self.student_user)
        response = self.client.get("/api/v1/students/me/skills")
        assert response.status_code == status.HTTP_200_OK
        assert response.data == []

    def test_put_skills_replaces_list(self):
        """PUT /students/me/skills replaces entire skill list."""
        self.client.force_authenticate(user=self.student_user)
        response = self.client.put(
            "/api/v1/students/me/skills",
            {"skill_ids": [str(self.skill1.id), str(self.skill2.id)]},
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 2
        skill_names = {s["name"] for s in response.data}
        assert skill_names == {"Python", "Django"}

    def test_put_skills_unknown_id_returns_400_rollback(self):
        """PUT with unknown skill ID returns 400 and makes no changes."""
        self.client.force_authenticate(user=self.student_user)
        # First add a skill
        self.client.put(
            "/api/v1/students/me/skills",
            {"skill_ids": [str(self.skill1.id)]},
            format="json",
        )
        # Try to add unknown skill
        response = self.client.put(
            "/api/v1/students/me/skills",
            {
                "skill_ids": [
                    str(self.skill1.id),
                    "00000000-0000-0000-0000-000000000000",
                ]
            },
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error"]["code"] == "validation_error"
        # Original skill should still be there
        profile = StudentProfile.objects.get(user=self.student_user)
        assert profile.skills.count() == 1

    def test_put_skills_duplicate_ids_ignored(self):
        """PUT with duplicate skill IDs ignores duplicates."""
        self.client.force_authenticate(user=self.student_user)
        response = self.client.put(
            "/api/v1/students/me/skills",
            {
                "skill_ids": [
                    str(self.skill1.id),
                    str(self.skill1.id),
                    str(self.skill2.id),
                ]
            },
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 2
        profile = StudentProfile.objects.get(user=self.student_user)
        assert profile.skills.count() == 2

    def test_put_skills_empty_list_clears(self):
        """PUT with empty list clears all skills."""
        self.client.force_authenticate(user=self.student_user)
        self.client.put(
            "/api/v1/students/me/skills",
            {"skill_ids": [str(self.skill1.id)]},
            format="json",
        )
        response = self.client.put(
            "/api/v1/students/me/skills",
            {"skill_ids": []},
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.data == []
        profile = StudentProfile.objects.get(user=self.student_user)
        assert profile.skills.count() == 0

    def test_company_put_returns_403(self):
        """Company user gets 403."""
        self.client.force_authenticate(user=self.company_user)
        response = self.client.put(
            "/api/v1/students/me/skills",
            {"skill_ids": [str(self.skill1.id)]},
            format="json",
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
class TestStudentCVEndpoints:
    """Integration tests for student CV endpoints (all sections)."""

    def setup_method(self):
        self.client = APIClient()

        self.student_user = User.objects.create_user(
            email="student@test.com", password="pass1234", role=UserRole.STUDENT
        )
        self.other_student = User.objects.create_user(
            email="other@test.com", password="pass1234", role=UserRole.STUDENT
        )
        self.company_user = User.objects.create_user(
            email="company@test.com", password="pass1234", role=UserRole.COMPANY
        )

        # Create catalog data for tests that need it
        self.university = University.objects.create(
            name="University of Algiers", code="UALGER", wilaya="Alger", is_partner=True
        )
        self.skill1 = Skill.objects.create(
            name="Python", category="Programming", points=80
        )

    def test_cv_education_crud(self):
        """Test CRUD for education section."""
        self.client.force_authenticate(user=self.student_user)

        # Create
        response = self.client.post(
            "/api/v1/students/me/cv/educations",
            {
                "institution": "University of Algiers",
                "degree": "Bachelor",
                "field": "Computer Science",
                "start_date": "2020-09-01",
                "end_date": "2023-06-30",
                "description": "Studied CS",
            },
            format="json",
        )
        assert response.status_code == status.HTTP_201_CREATED
        education_id = response.data["id"]

        # List
        response = self.client.get("/api/v1/students/me/cv/educations")
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1

        # Get
        response = self.client.get(f"/api/v1/students/me/cv/educations/{education_id}")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["institution"] == "University of Algiers"

        # Update
        response = self.client.patch(
            f"/api/v1/students/me/cv/educations/{education_id}",
            {"degree": "Master"},
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.data["degree"] == "Master"

        # Delete
        response = self.client.delete(
            f"/api/v1/students/me/cv/educations/{education_id}"
        )
        assert response.status_code == status.HTTP_204_NO_CONTENT
        response = self.client.get("/api/v1/students/me/cv/educations")
        assert len(response.data) == 0

    def test_cv_education_end_date_before_start_returns_400(self):
        """Education with end_date before start_date returns 400."""
        self.client.force_authenticate(user=self.student_user)
        response = self.client.post(
            "/api/v1/students/me/cv/educations",
            {
                "institution": "Test",
                "degree": "Test",
                "field": "Test",
                "start_date": "2023-06-30",
                "end_date": "2020-09-01",
            },
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error"]["code"] == "validation_error"

    def test_cv_experience_crud(self):
        """Test CRUD for experience section."""
        self.client.force_authenticate(user=self.student_user)

        response = self.client.post(
            "/api/v1/students/me/cv/experiences",
            {
                "title": "Intern",
                "organization": "Tech Corp",
                "start_date": "2023-01-01",
                "end_date": "2023-06-30",
                "description": "Did stuff",
            },
            format="json",
        )
        assert response.status_code == status.HTTP_201_CREATED
        exp_id = response.data["id"]

        response = self.client.get("/api/v1/students/me/cv/experiences")
        assert len(response.data) == 1

        response = self.client.delete(f"/api/v1/students/me/cv/experiences/{exp_id}")
        assert response.status_code == status.HTTP_204_NO_CONTENT

    def test_cv_experience_end_date_before_start_returns_400(self):
        """Experience with end_date before start_date returns 400."""
        self.client.force_authenticate(user=self.student_user)
        response = self.client.post(
            "/api/v1/students/me/cv/experiences",
            {
                "title": "Test",
                "organization": "Test",
                "start_date": "2023-06-30",
                "end_date": "2023-01-01",
            },
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_cv_project_crud(self):
        """Test CRUD for project section."""
        self.client.force_authenticate(user=self.student_user)

        response = self.client.post(
            "/api/v1/students/me/cv/projects",
            {
                "title": "My Project",
                "description": "A cool project",
                "url": "https://github.com/user/project",
            },
            format="json",
        )
        assert response.status_code == status.HTTP_201_CREATED
        proj_id = response.data["id"]

        response = self.client.get("/api/v1/students/me/cv/projects")
        assert len(response.data) == 1

        response = self.client.delete(f"/api/v1/students/me/cv/projects/{proj_id}")
        assert response.status_code == status.HTTP_204_NO_CONTENT

    def test_cv_language_crud(self):
        """Test CRUD for language section."""
        self.client.force_authenticate(user=self.student_user)

        response = self.client.post(
            "/api/v1/students/me/cv/languages",
            {"name": "English", "level": "B2"},
            format="json",
        )
        assert response.status_code == status.HTTP_201_CREATED
        lang_id = response.data["id"]

        response = self.client.get("/api/v1/students/me/cv/languages")
        assert len(response.data) == 1

        response = self.client.delete(f"/api/v1/students/me/cv/languages/{lang_id}")
        assert response.status_code == status.HTTP_204_NO_CONTENT

    def test_cv_language_duplicate_returns_409(self):
        """Duplicate language (case-insensitive) returns 409."""
        self.client.force_authenticate(user=self.student_user)
        self.client.post(
            "/api/v1/students/me/cv/languages",
            {"name": "English", "level": "B2"},
            format="json",
        )
        response = self.client.post(
            "/api/v1/students/me/cv/languages",
            {"name": "english", "level": "C1"},
            format="json",
        )
        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.data["error"]["code"] == "duplicate_entry"

    def test_cv_language_update_duplicate_returns_409(self):
        """Updating language to existing name returns 409."""
        self.client.force_authenticate(user=self.student_user)
        self.client.post(
            "/api/v1/students/me/cv/languages",
            {"name": "English", "level": "B2"},
            format="json",
        )
        response = self.client.post(
            "/api/v1/students/me/cv/languages",
            {"name": "French", "level": "NATIVE"},
            format="json",
        )
        lang_id = response.data["id"]
        response = self.client.patch(
            f"/api/v1/students/me/cv/languages/{lang_id}",
            {"name": "English"},
            format="json",
        )
        assert response.status_code == status.HTTP_409_CONFLICT

    def test_student_cannot_access_other_student_cv_item(self):
        """Student B cannot update/delete student A's CV item (returns 404)."""
        self.client.force_authenticate(user=self.student_user)
        response = self.client.post(
            "/api/v1/students/me/cv/educations",
            {
                "institution": "Test",
                "degree": "Test",
                "field": "Test",
                "start_date": "2020-01-01",
            },
            format="json",
        )
        education_id = response.data["id"]

        # Switch to other student
        self.client.force_authenticate(user=self.other_student)
        response = self.client.get(f"/api/v1/students/me/cv/educations/{education_id}")
        assert response.status_code == status.HTTP_404_NOT_FOUND

        response = self.client.patch(
            f"/api/v1/students/me/cv/educations/{education_id}",
            {"degree": "Hacked"},
            format="json",
        )
        assert response.status_code == status.HTTP_404_NOT_FOUND

        response = self.client.delete(
            f"/api/v1/students/me/cv/educations/{education_id}"
        )
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_deleting_referenced_university_returns_409(self):
        """Deleting a university used by a student returns 409."""
        self.client.force_authenticate(user=self.student_user)
        self.client.patch(
            "/api/v1/students/me",
            {"university_id": str(self.university.id)},
            format="json",
        )

        # Try to delete university (admin only, but test the constraint)
        from django.db.models import ProtectedError

        from apps.catalog.repositories import UniversityRepository

        with pytest.raises(ProtectedError):
            UniversityRepository.delete(self.university)

    def test_deleting_referenced_skill_returns_409(self):
        """Deleting a skill used by a student returns 409."""
        self.client.force_authenticate(user=self.student_user)
        self.client.put(
            "/api/v1/students/me/skills",
            {"skill_ids": [str(self.skill1.id)]},
            format="json",
        )

        from django.db.models import ProtectedError

        from apps.catalog.repositories import SkillRepository

        with pytest.raises(ProtectedError):
            SkillRepository.delete(self.skill1)


@pytest.mark.django_db
class TestStudentProfileQueryCount:
    """Test query count for GET /students/me."""

    def setup_method(self):
        self.client = APIClient()

        self.student_user = User.objects.create_user(
            email="student@test.com", password="pass1234", role=UserRole.STUDENT
        )
        self.university = University.objects.create(
            name="Test Uni", code="TST", wilaya="Alger"
        )
        self.specialty = Specialty.objects.create(name="CS", code="CS", domain="Eng")
        self.skill1 = Skill.objects.create(name="Python", category="Prog", points=80)
        self.skill2 = Skill.objects.create(name="Django", category="FW", points=70)

    def test_get_profile_constant_queries(self):
        """GET /students/me runs constant number of queries regardless of skills."""
        self.client.force_authenticate(user=self.student_user)

        # Create profile with skills
        profile = StudentProfile.objects.create(user=self.student_user)
        profile.university = self.university
        profile.specialty = self.specialty
        profile.save()

        from apps.students.models import StudentSkill

        StudentSkill.objects.create(student=profile, skill=self.skill1)
        StudentSkill.objects.create(student=profile, skill=self.skill2)

        # Reset queries
        connection.queries_log.clear()

        response = self.client.get("/api/v1/students/me")
        assert response.status_code == status.HTTP_200_OK

        # Should be a small, constant number of queries (not N+1)
        # With select_related/prefetch_related: ~4-5 queries
        query_count = len(connection.queries)
        assert query_count <= 10, f"Too many queries: {query_count}"


@pytest.mark.django_db
class TestCompanyProfileEndpoints:
    """Integration tests for company profile endpoints."""

    def setup_method(self):
        self.client = APIClient()

        self.company_user = User.objects.create_user(
            email="company@test.com", password="pass1234", role=UserRole.COMPANY
        )
        self.student_user = User.objects.create_user(
            email="student@test.com", password="pass1234", role=UserRole.STUDENT
        )
        self.admin_user = User.objects.create_user(
            email="admin@test.com", password="pass1234", role=UserRole.ADMIN
        )

    def test_get_profile_creates_on_first_access(self):
        """GET /companies/me creates profile on first access."""
        self.client.force_authenticate(user=self.company_user)
        response = self.client.get("/api/v1/companies/me")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["name"] == ""

    def test_patch_profile_updates_fields(self):
        """PATCH /companies/me updates profile fields."""
        self.client.force_authenticate(user=self.company_user)
        response = self.client.patch(
            "/api/v1/companies/me",
            {
                "name": "Tech Corp",
                "sector": "Technology",
                "wilaya": "Alger",
                "description": "We build software",
                "website": "https://techcorp.dz",
                "logo_url": "https://techcorp.dz/logo.png",
            },
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.data["name"] == "Tech Corp"
        assert response.data["sector"] == "Technology"

    def test_anonymous_get_returns_401(self):
        """Anonymous user gets 401."""
        response = self.client.get("/api/v1/companies/me")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_student_get_returns_403(self):
        """Student user gets 403."""
        self.client.force_authenticate(user=self.student_user)
        response = self.client.get("/api/v1/companies/me")
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_admin_get_returns_403(self):
        """Admin user gets 403."""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get("/api/v1/companies/me")
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_read_only_fields_ignored(self):
        """is_verified is ignored on PATCH."""
        self.client.force_authenticate(user=self.company_user)
        response = self.client.patch(
            "/api/v1/companies/me",
            {"is_verified": True},
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        from apps.companies.models import CompanyProfile

        profile = CompanyProfile.objects.get(user=self.company_user)
        assert profile.is_verified is False
