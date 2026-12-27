"""Integration tests for offers app."""

from datetime import date, timedelta

import pytest
from django.db import connection
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.catalog.models import Skill, University
from apps.companies.models import CompanyProfile
from apps.offers.models import InternshipOffer
from apps.students.models import StudentProfile


@pytest.mark.django_db
class TestOfferEndpoints:
    """Integration tests for offer endpoints."""

    def setup_method(self):
        self.client = APIClient()

        # Create users
        self.company_user = User.objects.create_user(
            email="company@test.com", password="pass1234", role=UserRole.COMPANY
        )
        self.company_user2 = User.objects.create_user(
            email="company2@test.com", password="pass1234", role=UserRole.COMPANY
        )
        self.student_user = User.objects.create_user(
            email="student@test.com", password="pass1234", role=UserRole.STUDENT
        )
        self.student_user2 = User.objects.create_user(
            email="student2@test.com", password="pass1234", role=UserRole.STUDENT
        )
        self.admin_user = User.objects.create_user(
            email="admin@test.com", password="pass1234", role=UserRole.ADMIN
        )

        # Create company profiles
        self.company = CompanyProfile.objects.create(
            user=self.company_user,
            name="Tech Corp",
            sector="Technology",
            wilaya="Alger",
        )
        self.company2 = CompanyProfile.objects.create(
            user=self.company_user2, name="Other Corp", sector="Tech", wilaya="Oran"
        )

        # Create catalog data
        self.university = University.objects.create(
            name="University of Algiers", code="UALGER", wilaya="Alger", is_partner=True
        )
        self.university2 = University.objects.create(
            name="University of Oran", code="UORAN", wilaya="Oran", is_partner=True
        )
        self.skill1 = Skill.objects.create(
            name="Python", category="Programming", points=80
        )
        self.skill2 = Skill.objects.create(
            name="Django", category="Framework", points=70
        )
        self.skill3 = Skill.objects.create(name="React", category="Frontend", points=60)

        # Create student profiles
        self.student_profile = StudentProfile.objects.create(
            user=self.student_user, university=self.university
        )
        self.student_no_uni = StudentProfile.objects.create(user=self.student_user2)

    def _auth_company(self):
        self.client.force_authenticate(user=self.company_user)

    def _auth_company2(self):
        self.client.force_authenticate(user=self.company_user2)

    def _auth_student(self):
        self.client.force_authenticate(user=self.student_user)

    def _auth_student2(self):
        self.client.force_authenticate(user=self.student_user2)

    def _create_draft_offer(self, **overrides):
        """Helper to create a draft offer."""
        data = {
            "title": "Software Engineer Intern",
            "description": "Join our team",
            "type": "STAGE",
            "duration_months": 6,
            "wilaya": "Alger",
            "is_remote": False,
            "deadline": (date.today() + timedelta(days=30)).isoformat(),
            "is_restricted": False,
            "skill_ids": [str(self.skill1.id), str(self.skill2.id)],
            "university_ids": [],
        }
        data.update(overrides)
        return data

    # === Company: Create Offer ===

    def test_company_create_offer_success(self):
        """POST /offers creates DRAFT offer."""
        self._auth_company()
        data = self._create_draft_offer()
        response = self.client.post("/api/v1/offers", data, format="json")
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["status"] == "DRAFT"
        assert response.data["title"] == "Software Engineer Intern"
        assert len(response.data["skills"]) == 2
        skill_names = {s["name"] for s in response.data["skills"]}
        assert skill_names == {"Python", "Django"}

    def test_company_create_offer_unknown_skill_returns_400(self):
        """POST with unknown skill_id returns 400 and no offer created."""
        self._auth_company()
        data = self._create_draft_offer(
            skill_ids=[str(self.skill1.id), "00000000-0000-0000-0000-000000000000"]
        )
        response = self.client.post("/api/v1/offers", data, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error"]["code"] == "validation_error"
        assert InternshipOffer.objects.count() == 0

    def test_company_create_offer_unknown_university_returns_400(self):
        """POST with unknown university_id returns 400 and no offer created."""
        self._auth_company()
        data = self._create_draft_offer(
            is_restricted=True,
            university_ids=[
                str(self.university.id),
                "00000000-0000-0000-0000-000000000000",
            ],
        )
        response = self.client.post("/api/v1/offers", data, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error"]["code"] == "validation_error"
        assert InternshipOffer.objects.count() == 0

    def test_student_create_offer_returns_403(self):
        """Student cannot create offer."""
        self._auth_student()
        data = self._create_draft_offer()
        response = self.client.post("/api/v1/offers", data, format="json")
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_anonymous_create_offer_returns_401(self):
        """Anonymous cannot create offer."""
        data = self._create_draft_offer()
        response = self.client.post("/api/v1/offers", data, format="json")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    # === Company: List Offers ===

    def test_company_list_offers(self):
        """GET /companies/me/offers lists company's offers."""
        # Create offers in different statuses
        InternshipOffer.objects.create(
            company=self.company,
            title="Offer 1",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.DRAFT,
        )
        InternshipOffer.objects.create(
            company=self.company,
            title="Offer 2",
            description="Desc",
            type=InternshipOffer.Type.PFE,
            duration_months=6,
            wilaya="Oran",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
        )
        # Other company's offer should not appear
        InternshipOffer.objects.create(
            company=self.company2,
            title="Other Offer",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
        )

        self._auth_company()
        response = self.client.get("/api/v1/companies/me/offers")
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["results"]) == 2
        titles = {o["title"] for o in response.data["results"]}
        assert titles == {"Offer 1", "Offer 2"}

    def test_company_list_offers_filter_status(self):
        """GET /companies/me/offers?status= filters by status."""
        InternshipOffer.objects.create(
            company=self.company,
            title="Draft Offer",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.DRAFT,
        )
        InternshipOffer.objects.create(
            company=self.company,
            title="Published Offer",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
        )

        self._auth_company()
        response = self.client.get("/api/v1/companies/me/offers?status=DRAFT")
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["results"]) == 1
        assert response.data["results"][0]["title"] == "Draft Offer"

    # === Company: Get Offer Detail ===

    def test_company_get_own_offer(self):
        """Company can get own offer detail."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="My Offer",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
        )
        self._auth_company()
        response = self.client.get(f"/api/v1/companies/me/offers/{offer.id}")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["title"] == "My Offer"
        assert "allowed_universities" in response.data

    def test_company_get_other_company_offer_returns_404(self):
        """Company cannot get other company's offer (404)."""
        offer = InternshipOffer.objects.create(
            company=self.company2,
            title="Other Offer",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Oran",
            deadline=date.today() + timedelta(days=30),
        )
        self._auth_company()
        response = self.client.get(f"/api/v1/companies/me/offers/{offer.id}")
        assert response.status_code == status.HTTP_404_NOT_FOUND

    # === Company: Update Offer ===

    def test_company_update_draft_offer(self):
        """Company can update DRAFT offer."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Original",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.DRAFT,
        )
        self._auth_company()
        response = self.client.patch(
            f"/api/v1/companies/me/offers/{offer.id}",
            {"title": "Updated", "duration_months": 3},
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.data["title"] == "Updated"
        assert response.data["duration_months"] == 3

    def test_company_update_published_offer(self):
        """Company can update PUBLISHED offer."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Original",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
        )
        self._auth_company()
        response = self.client.patch(
            f"/api/v1/companies/me/offers/{offer.id}",
            {"title": "Updated"},
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.data["title"] == "Updated"

    def test_company_update_closed_offer_returns_409(self):
        """Company cannot update CLOSED offer."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Original",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.CLOSED,
        )
        self._auth_company()
        response = self.client.patch(
            f"/api/v1/companies/me/offers/{offer.id}",
            {"title": "Updated"},
            format="json",
        )
        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.data["error"]["code"] == "invalid_transition"

    def test_company_update_skill_ids_replaces_atomically(self):
        """PATCH with skill_ids replaces atomically."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Original",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.DRAFT,
        )
        offer.offer_skills.create(skill=self.skill1)

        self._auth_company()
        response = self.client.patch(
            f"/api/v1/companies/me/offers/{offer.id}",
            {"skill_ids": [str(self.skill2.id), str(self.skill3.id)]},
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        skill_names = {s["name"] for s in response.data["skills"]}
        assert skill_names == {"Django", "React"}

    def test_company_update_unknown_skill_returns_400_rollback(self):
        """PATCH with unknown skill_id returns 400 and rolls back."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Original",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.DRAFT,
        )
        offer.offer_skills.create(skill=self.skill1)

        self._auth_company()
        response = self.client.patch(
            f"/api/v1/companies/me/offers/{offer.id}",
            {
                "skill_ids": [
                    str(self.skill1.id),
                    "00000000-0000-0000-0000-000000000000",
                ]
            },
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        # Original skill should still be there
        offer.refresh_from_db()
        assert offer.offer_skills.count() == 1
        assert offer.offer_skills.first().skill == self.skill1

    def test_company_update_university_ids_replaces(self):
        """PATCH with university_ids replaces atomically."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Original",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.DRAFT,
            is_restricted=True,
        )
        offer.allowed_universities.create(university=self.university)

        self._auth_company()
        response = self.client.patch(
            f"/api/v1/companies/me/offers/{offer.id}",
            {"university_ids": [str(self.university2.id)]},
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        uni_names = {u["name"] for u in response.data["allowed_universities"]}
        assert uni_names == {"University of Oran"}

    def test_company_update_university_ids_ignored_when_not_restricted(self):
        """PATCH university_ids ignored when is_restricted=false."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Original",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.DRAFT,
            is_restricted=False,
        )

        self._auth_company()
        response = self.client.patch(
            f"/api/v1/companies/me/offers/{offer.id}",
            {"university_ids": [str(self.university.id)]},
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.data["is_restricted"] is False
        assert response.data["allowed_universities"] == []

    def test_company_update_status_ignored(self):
        """PATCH cannot change status directly."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Original",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.DRAFT,
        )
        self._auth_company()
        response = self.client.patch(
            f"/api/v1/companies/me/offers/{offer.id}",
            {"status": "PUBLISHED"},
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == "DRAFT"  # Unchanged

    # === Company: Delete Offer ===

    def test_company_delete_draft_offer(self):
        """Company can delete DRAFT offer."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="To Delete",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.DRAFT,
        )
        self._auth_company()
        response = self.client.delete(f"/api/v1/companies/me/offers/{offer.id}")
        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert not InternshipOffer.objects.filter(id=offer.id).exists()

    def test_company_delete_published_offer_returns_409(self):
        """Company cannot delete PUBLISHED offer."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="To Delete",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
        )
        self._auth_company()
        response = self.client.delete(f"/api/v1/companies/me/offers/{offer.id}")
        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.data["error"]["code"] == "invalid_transition"

    # === Company: Publish Offer ===

    def test_company_publish_draft_success(self):
        """Company can publish DRAFT with all requirements."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="To Publish",
            description="Description",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.DRAFT,
        )
        self._auth_company()
        response = self.client.post(f"/api/v1/companies/me/offers/{offer.id}/publish")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == "PUBLISHED"

    def test_company_publish_missing_company_name_returns_422(self):
        """Publish fails if company name not set."""
        # Create a new company user with empty name
        user_no_name = User.objects.create_user(
            email="noname@test.com", password="pass1234", role=UserRole.COMPANY
        )
        company_no_name = CompanyProfile.objects.create(
            user=user_no_name, name="", sector="Tech", wilaya="Alger"
        )
        offer = InternshipOffer.objects.create(
            company=company_no_name,
            title="Test",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.DRAFT,
        )
        self.client.force_authenticate(user=user_no_name)
        response = self.client.post(f"/api/v1/companies/me/offers/{offer.id}/publish")
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        assert response.data["error"]["code"] == "business_rule_violation"
        assert "company name" in response.data["error"]["details"]["missing"]

    def test_company_publish_missing_title_returns_422(self):
        """Publish fails if title empty."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.DRAFT,
        )
        self._auth_company()
        response = self.client.post(f"/api/v1/companies/me/offers/{offer.id}/publish")
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        assert "title" in response.data["error"]["details"]["missing"]

    def test_company_publish_missing_description_returns_422(self):
        """Publish fails if description empty."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Test",
            description="",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.DRAFT,
        )
        self._auth_company()
        response = self.client.post(f"/api/v1/companies/me/offers/{offer.id}/publish")
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        assert "description" in response.data["error"]["details"]["missing"]

    def test_company_publish_past_deadline_returns_422(self):
        """Publish fails if deadline in past."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Test",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() - timedelta(days=1),
            status=InternshipOffer.Status.DRAFT,
        )
        self._auth_company()
        response = self.client.post(f"/api/v1/companies/me/offers/{offer.id}/publish")
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        assert (
            "deadline must be today or later"
            in response.data["error"]["details"]["missing"]
        )

    def test_company_publish_restricted_no_university_returns_422(self):
        """Publish restricted fails without allowed university."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Test",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.DRAFT,
            is_restricted=True,
        )
        self._auth_company()
        response = self.client.post(f"/api/v1/companies/me/offers/{offer.id}/publish")
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        assert (
            "at least one allowed university"
            in response.data["error"]["details"]["missing"]
        )

    def test_company_publish_published_returns_409(self):
        """Publish fails if already PUBLISHED."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Test",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
        )
        self._auth_company()
        response = self.client.post(f"/api/v1/companies/me/offers/{offer.id}/publish")
        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.data["error"]["code"] == "invalid_transition"

    # === Company: Close Offer ===

    def test_company_close_published_success(self):
        """Company can close PUBLISHED offer."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Test",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
        )
        self._auth_company()
        response = self.client.post(f"/api/v1/companies/me/offers/{offer.id}/close")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == "CLOSED"

    def test_company_close_draft_returns_409(self):
        """Close fails if DRAFT."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Test",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.DRAFT,
        )
        self._auth_company()
        response = self.client.post(f"/api/v1/companies/me/offers/{offer.id}/close")
        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.data["error"]["code"] == "invalid_transition"

    def test_company_close_closed_returns_409(self):
        """Close fails if already CLOSED."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Test",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.CLOSED,
        )
        self._auth_company()
        response = self.client.post(f"/api/v1/companies/me/offers/{offer.id}/close")
        assert response.status_code == status.HTTP_409_CONFLICT

    # === Student: List Offers ===

    def test_student_list_published_unrestricted(self):
        """Student sees PUBLISHED unrestricted offers."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Visible Offer",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
            is_restricted=False,
        )
        offer.offer_skills.create(skill=self.skill1)

        self._auth_student()
        response = self.client.get("/api/v1/offers")
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["results"]) == 1
        assert response.data["results"][0]["title"] == "Visible Offer"
        assert "allowed_universities" not in response.data["results"][0]

    def test_student_list_restricted_with_uni(self):
        """Student with allowed university sees restricted offer."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Restricted Offer",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
            is_restricted=True,
        )
        offer.allowed_universities.create(university=self.university)

        self._auth_student()
        response = self.client.get("/api/v1/offers")
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["results"]) == 1
        assert response.data["results"][0]["title"] == "Restricted Offer"

    def test_student_list_restricted_without_uni_hidden(self):
        """Student without university cannot see restricted offer."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Restricted Offer",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
            is_restricted=True,
        )
        offer.allowed_universities.create(university=self.university)

        self._auth_student2()  # No university
        response = self.client.get("/api/v1/offers")
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["results"]) == 0

    def test_student_list_restricted_wrong_uni_hidden(self):
        """Student with different university cannot see restricted offer."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Restricted Offer",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
            is_restricted=True,
        )
        offer.allowed_universities.create(university=self.university)

        # Create student with different university
        student3 = User.objects.create_user(
            email="student3@test.com", password="pass1234", role=UserRole.STUDENT
        )
        StudentProfile.objects.create(user=student3, university=self.university2)
        self.client.force_authenticate(user=student3)

        response = self.client.get("/api/v1/offers")
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["results"]) == 0

    def test_student_list_draft_hidden(self):
        """Student cannot see DRAFT offers."""
        InternshipOffer.objects.create(
            company=self.company,
            title="Draft Offer",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.DRAFT,
        )

        self._auth_student()
        response = self.client.get("/api/v1/offers")
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["results"]) == 0

    def test_student_list_closed_hidden(self):
        """Student cannot see CLOSED offers."""
        InternshipOffer.objects.create(
            company=self.company,
            title="Closed Offer",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.CLOSED,
        )

        self._auth_student()
        response = self.client.get("/api/v1/offers")
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["results"]) == 0

    def test_student_list_expired_hidden(self):
        """Student cannot see expired offers."""
        InternshipOffer.objects.create(
            company=self.company,
            title="Expired Offer",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() - timedelta(days=1),
            status=InternshipOffer.Status.PUBLISHED,
        )

        self._auth_student()
        response = self.client.get("/api/v1/offers")
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["results"]) == 0

    def test_student_list_filter_type(self):
        """Student can filter by type."""
        InternshipOffer.objects.create(
            company=self.company,
            title="Stage Offer",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
        )
        InternshipOffer.objects.create(
            company=self.company,
            title="PFE Offer",
            description="Desc",
            type=InternshipOffer.Type.PFE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
        )

        self._auth_student()
        response = self.client.get("/api/v1/offers?type=STAGE")
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["results"]) == 1
        assert response.data["results"][0]["type"] == "STAGE"

    def test_student_list_filter_wilaya(self):
        """Student can filter by wilaya."""
        InternshipOffer.objects.create(
            company=self.company,
            title="Alger Offer",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
        )
        InternshipOffer.objects.create(
            company=self.company,
            title="Oran Offer",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Oran",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
        )

        self._auth_student()
        response = self.client.get("/api/v1/offers?wilaya=Alger")
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["results"]) == 1
        assert response.data["results"][0]["wilaya"] == "Alger"

    def test_student_list_filter_is_remote(self):
        """Student can filter by is_remote."""
        InternshipOffer.objects.create(
            company=self.company,
            title="Remote Offer",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
            is_remote=True,
        )
        InternshipOffer.objects.create(
            company=self.company,
            title="On-site Offer",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
            is_remote=False,
        )

        self._auth_student()
        response = self.client.get("/api/v1/offers?is_remote=true")
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["results"]) == 1
        assert response.data["results"][0]["is_remote"] is True

    def test_student_list_search(self):
        """Student can search in title, description, company name."""
        InternshipOffer.objects.create(
            company=self.company,
            title="Python Developer",
            description="Work with Python",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
        )
        InternshipOffer.objects.create(
            company=self.company,
            title="Java Developer",
            description="Work with Java",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
        )

        self._auth_student()
        response = self.client.get("/api/v1/offers?search=Python")
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["results"]) == 1
        assert "Python" in response.data["results"][0]["title"]

    def test_student_list_filter_skills(self):
        """Student can filter by skills (any match)."""
        offer1 = InternshipOffer.objects.create(
            company=self.company,
            title="Python Offer",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
        )
        offer1.offer_skills.create(skill=self.skill1)  # Python

        offer2 = InternshipOffer.objects.create(
            company=self.company,
            title="React Offer",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
        )
        offer2.offer_skills.create(skill=self.skill3)  # React

        self._auth_student()
        response = self.client.get(f"/api/v1/offers?skills={self.skill1.id}")
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["results"]) == 1
        assert response.data["results"][0]["title"] == "Python Offer"

    def test_student_list_skills_no_duplicates(self):
        """Student skills filter returns distinct offers."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Full Stack",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
        )
        offer.offer_skills.create(skill=self.skill1)
        offer.offer_skills.create(skill=self.skill2)

        self._auth_student()
        response = self.client.get(
            f"/api/v1/offers?skills={self.skill1.id},{self.skill2.id}"
        )
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["results"]) == 1

    # === Student: Get Offer Detail ===

    def test_student_get_visible_offer(self):
        """Student can get visible offer detail."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Visible Offer",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.PUBLISHED,
            is_restricted=False,
        )
        offer.offer_skills.create(skill=self.skill1)

        self._auth_student()
        response = self.client.get(f"/api/v1/offers/{offer.id}")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["title"] == "Visible Offer"
        assert "allowed_universities" not in response.data

    def test_student_get_hidden_offer_returns_404(self):
        """Student gets 404 for hidden offer (draft, expired, restricted wrong uni)."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Hidden Offer",
            description="Desc",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            status=InternshipOffer.Status.DRAFT,
        )

        self._auth_student()
        response = self.client.get(f"/api/v1/offers/{offer.id}")
        assert response.status_code == status.HTTP_404_NOT_FOUND

    # === Company cannot access student endpoints ===

    def test_company_student_list_returns_403(self):
        """Company accessing student list gets 403."""
        self._auth_company()
        response = self.client.get("/api/v1/offers")
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_student_company_list_returns_403(self):
        """Student accessing company list gets 403."""
        self._auth_student()
        response = self.client.get("/api/v1/companies/me/offers")
        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
class TestOfferQueryCount:
    """Test query count for offer list endpoints."""

    def setup_method(self):
        self.client = APIClient()

        self.company_user = User.objects.create_user(
            email="company@test.com", password="pass1234", role=UserRole.COMPANY
        )
        self.student_user = User.objects.create_user(
            email="student@test.com", password="pass1234", role=UserRole.STUDENT
        )

        self.company = CompanyProfile.objects.create(
            user=self.company_user, name="Tech Corp", sector="Tech", wilaya="Alger"
        )
        self.university = University.objects.create(
            name="University of Algiers", code="UALGER", wilaya="Alger", is_partner=True
        )
        self.student_profile = StudentProfile.objects.create(
            user=self.student_user, university=self.university
        )
        self.skill1 = Skill.objects.create(
            name="Python", category="Programming", points=80
        )
        self.skill2 = Skill.objects.create(
            name="Django", category="Framework", points=70
        )

        # Create offers with skills
        for i in range(5):
            offer = InternshipOffer.objects.create(
                company=self.company,
                title=f"Offer {i}",
                description="Desc",
                type=InternshipOffer.Type.STAGE,
                duration_months=6,
                wilaya="Alger",
                deadline=date.today() + timedelta(days=30),
                status=InternshipOffer.Status.PUBLISHED,
            )
            offer.offer_skills.create(skill=self.skill1)
            offer.offer_skills.create(skill=self.skill2)

    def test_company_list_constant_queries(self):
        """Company offer list runs constant queries."""
        self.client.force_authenticate(user=self.company_user)
        connection.queries_log.clear()

        response = self.client.get("/api/v1/companies/me/offers")
        assert response.status_code == status.HTTP_200_OK

        query_count = len(connection.queries)
        # Should be small constant number
        assert query_count <= 10, f"Too many queries: {query_count}"

    def test_student_list_constant_queries(self):
        """Student offer list runs constant queries."""
        self.client.force_authenticate(user=self.student_user)
        connection.queries_log.clear()

        response = self.client.get("/api/v1/offers")
        assert response.status_code == status.HTTP_200_OK

        query_count = len(connection.queries)
        # Should be small constant number
        assert query_count <= 10, f"Too many queries: {query_count}"
