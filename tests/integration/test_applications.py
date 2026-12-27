"""Integration tests for the applications app."""

import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.applications.models import (
    Application,
    ApplicationStatus,
    ApplicationStatusHistory,
)
from apps.applications.repositories import (
    ApplicationRepository,
    ApplicationStatusHistoryRepository,
)
from apps.catalog.models import Skill, University
from apps.companies.models import CompanyProfile
from apps.offers.models import (
    InternshipOffer,
    OfferAllowedUniversity,
    OfferSkill,
)
from apps.students.models import (
    CVEducation,
    CVExperience,
    CVLanguage,
    CVProject,
    StudentProfile,
    StudentSkill,
)

VALID_PAIRS = {
    ("RECEIVED", "IN_REVIEW"),
    ("RECEIVED", "REJECTED"),
    ("IN_REVIEW", "INTERVIEW"),
    ("IN_REVIEW", "REJECTED"),
    ("INTERVIEW", "ACCEPTED"),
    ("INTERVIEW", "REJECTED"),
}
ALL_STATUSES = ["RECEIVED", "IN_REVIEW", "INTERVIEW", "ACCEPTED", "REJECTED"]
INVALID_PAIRS = [
    (a, b)
    for a in ALL_STATUSES
    for b in ALL_STATUSES
    if (a, b) not in VALID_PAIRS
]


@pytest.mark.django_db
class TestApplicationEndpoints:
    """Integration tests for application endpoints."""

    def setup_method(self):
        self.client = APIClient()

        # Users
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
        self.student_user3 = User.objects.create_user(
            email="student3@test.com", password="pass1234", role=UserRole.STUDENT
        )
        self.admin_user = User.objects.create_user(
            email="admin@test.com", password="pass1234", role=UserRole.ADMIN
        )

        # Company profiles
        self.company = CompanyProfile.objects.create(
            user=self.company_user,
            name="Tech Corp",
            sector="Technology",
            wilaya="Alger",
        )
        self.company2 = CompanyProfile.objects.create(
            user=self.company_user2,
            name="Other Corp",
            sector="Tech",
            wilaya="Oran",
        )

        # Catalog
        self.university = University.objects.create(
            name="University of Algiers",
            code="UALGER",
            wilaya="Alger",
            is_partner=True,
        )
        self.university2 = University.objects.create(
            name="University of Oran",
            code="UORAN",
            wilaya="Oran",
            is_partner=True,
        )
        self.skill1 = Skill.objects.create(
            name="Python", category="Programming", points=80
        )
        self.skill2 = Skill.objects.create(
            name="Django", category="Framework", points=70
        )
        self.skill3 = Skill.objects.create(
            name="React", category="Frontend", points=60
        )

        # Student profiles: A has university + Python only; B other uni; C no uni
        self.student_profile = StudentProfile.objects.create(
            user=self.student_user,
            university=self.university,
            first_name="Amina",
            last_name="Test",
        )
        self.student_profile2 = StudentProfile.objects.create(
            user=self.student_user2, university=self.university2
        )
        self.student_profile3 = StudentProfile.objects.create(user=self.student_user3)
        StudentSkill.objects.create(student=self.student_profile, skill=self.skill1)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _auth(self, user):
        self.client.force_authenticate(user=user)

    def _make_offer(
        self,
        company=None,
        *,
        status=InternshipOffer.Status.PUBLISHED,
        skills=None,
        is_restricted=False,
        allowed_universities=None,
        deadline=None,
        **overrides,
    ):
        data = {
            "company": company or self.company,
            "title": "Software Engineer Intern",
            "description": "Join our team",
            "type": InternshipOffer.Type.STAGE,
            "duration_months": 6,
            "wilaya": "Alger",
            "is_remote": False,
            "deadline": deadline or (date.today() + timedelta(days=30)),
            "status": status,
            "is_restricted": is_restricted,
        }
        data.update(overrides)
        offer = InternshipOffer.objects.create(**data)
        for skill in (self.skill1, self.skill2) if skills is None else skills:
            OfferSkill.objects.create(offer=offer, skill=skill)
        for uni in allowed_universities or []:
            OfferAllowedUniversity.objects.create(offer=offer, university=uni)
        return offer

    def _make_application(
        self, student_user=None, offer=None, status_value="RECEIVED", match_score=None
    ):
        return Application.objects.create(
            student=student_user or self.student_user,
            offer=offer or self._make_offer(),
            status=status_value,
            match_score=match_score,
        )

    def _apply(self, offer, data=None):
        return self.client.post(
            f"/api/v1/offers/{offer.id}/apply", data or {}, format="json"
        )

    def _patch_status(self, application, new_status, note=""):
        return self.client.patch(
            f"/api/v1/applications/{application.id}/status",
            {"status": new_status, "note": note},
            format="json",
        )

    # ------------------------------------------------------------------
    # Apply rules
    # ------------------------------------------------------------------

    def test_apply_success_creates_application_with_score_and_history(self):
        offer = self._make_offer()
        self._auth(self.student_user)

        response = self._apply(offer, {"cover_letter": "I am motivated"})

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["status"] == "RECEIVED"
        # Python 80 / (80 + 70) = 53.33
        assert Decimal(str(response.data["match_score"])) == Decimal("53.33")
        assert response.data["cover_letter"] == "I am motivated"
        assert len(response.data["history"]) == 1

        application = Application.objects.get(offer=offer, student=self.student_user)
        assert application.status == ApplicationStatus.RECEIVED
        assert application.match_score == Decimal("53.33")
        history = ApplicationStatusHistory.objects.filter(application=application)
        assert history.count() == 1
        row = history.first()
        assert row.from_status == ""
        assert row.to_status == "RECEIVED"
        assert row.changed_by == self.student_user

    def test_apply_unknown_offer_returns_404(self):
        self._auth(self.student_user)
        response = self.client.post(
            f"/api/v1/offers/{uuid.uuid4()}/apply", {}, format="json"
        )
        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.data["error"]["code"] == "not_found"

    def test_apply_draft_offer_returns_404(self):
        offer = self._make_offer(status=InternshipOffer.Status.DRAFT)
        self._auth(self.student_user)
        response = self._apply(offer)
        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.data["error"]["code"] == "not_found"
        assert Application.objects.count() == 0

    def test_apply_closed_offer_returns_400(self):
        offer = self._make_offer(status=InternshipOffer.Status.CLOSED)
        self._auth(self.student_user)
        response = self._apply(offer)
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error"]["code"] == "offer_not_available"
        assert Application.objects.count() == 0

    def test_apply_past_deadline_returns_400(self):
        offer = self._make_offer(deadline=date.today() - timedelta(days=1))
        self._auth(self.student_user)
        response = self._apply(offer)
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error"]["code"] == "offer_not_available"
        assert Application.objects.count() == 0

    def test_apply_already_applied_returns_409(self):
        offer = self._make_offer()
        self._auth(self.student_user)
        assert self._apply(offer).status_code == status.HTTP_201_CREATED

        response = self._apply(offer)
        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.data["error"]["code"] == "duplicate_application"
        assert Application.objects.count() == 1

    def test_apply_closed_after_applying_returns_400_before_duplicate(self):
        """Rule order: CLOSED (400) is checked before duplicate (409)."""
        offer = self._make_offer()
        self._auth(self.student_user)
        assert self._apply(offer).status_code == status.HTTP_201_CREATED

        offer.status = InternshipOffer.Status.CLOSED
        offer.save(update_fields=["status"])

        response = self._apply(offer)
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error"]["code"] == "offer_not_available"

    def test_apply_handles_database_integrity_error_as_duplicate(self, monkeypatch):
        offer = self._make_offer()
        self._auth(self.student_user)
        assert self._apply(offer).status_code == status.HTTP_201_CREATED

        # Simulate a race: the pre-check sees nothing, the DB constraint fires.
        monkeypatch.setattr(
            ApplicationRepository,
            "get_by_student_and_offer",
            staticmethod(lambda student, offer: None),
        )
        response = self._apply(offer)
        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.data["error"]["code"] == "duplicate_application"
        assert Application.objects.count() == 1

    def test_apply_restricted_student_university_not_allowed_returns_403(self):
        offer = self._make_offer(
            is_restricted=True, allowed_universities=[self.university]
        )
        self._auth(self.student_user2)  # university2 not allowed
        response = self._apply(offer)
        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert response.data["error"]["code"] == "offer_restricted"
        assert Application.objects.count() == 0

    def test_apply_restricted_student_without_university_returns_403(self):
        offer = self._make_offer(
            is_restricted=True, allowed_universities=[self.university]
        )
        self._auth(self.student_user3)  # no university
        response = self._apply(offer)
        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert response.data["error"]["code"] == "offer_restricted"
        assert Application.objects.count() == 0

    def test_apply_restricted_student_university_allowed_returns_201(self):
        offer = self._make_offer(
            is_restricted=True, allowed_universities=[self.university]
        )
        self._auth(self.student_user)  # university allowed
        response = self._apply(offer)
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["status"] == "RECEIVED"

    def test_apply_company_returns_403(self):
        offer = self._make_offer()
        self._auth(self.company_user)
        response = self._apply(offer)
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_apply_anonymous_returns_401(self):
        offer = self._make_offer()
        response = self._apply(offer)
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_apply_ignores_status_and_match_score_from_student_payload(self):
        offer = self._make_offer()
        self._auth(self.student_user)
        response = self._apply(
            offer, {"status": "ACCEPTED", "match_score": "100.00"}
        )
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["status"] == "RECEIVED"
        assert Decimal(str(response.data["match_score"])) == Decimal("53.33")

    # ------------------------------------------------------------------
    # Status transitions
    # ------------------------------------------------------------------

    @pytest.mark.parametrize(("current", "target"), sorted(VALID_PAIRS))
    def test_valid_transition(self, current, target):
        offer = self._make_offer()
        application = self._make_application(offer=offer, status_value=current)
        self._auth(self.company_user)

        response = self._patch_status(application, target, note="moving on")

        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == target
        application.refresh_from_db()
        assert application.status == target
        row = ApplicationStatusHistory.objects.get(application=application)
        assert row.from_status == current
        assert row.to_status == target
        assert row.changed_by == self.company_user
        assert row.note == "moving on"

    @pytest.mark.parametrize(("current", "target"), INVALID_PAIRS)
    def test_invalid_transition_returns_409(self, current, target):
        offer = self._make_offer()
        application = self._make_application(offer=offer, status_value=current)
        self._auth(self.company_user)

        response = self._patch_status(application, target)

        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.data["error"]["code"] == "invalid_transition"
        application.refresh_from_db()
        assert application.status == current
        assert ApplicationStatusHistory.objects.filter(
            application=application
        ).count() == 0

    def test_unknown_status_returns_409(self):
        offer = self._make_offer()
        application = self._make_application(offer=offer)
        self._auth(self.company_user)
        response = self._patch_status(application, "BOGUS")
        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.data["error"]["code"] == "invalid_transition"

    def test_status_change_rolls_back_if_history_write_fails(self, monkeypatch):
        offer = self._make_offer()
        application = self._make_application(offer=offer)
        self._auth(self.company_user)

        def boom(*args, **kwargs):
            raise RuntimeError("history write failed")

        monkeypatch.setattr(ApplicationStatusHistoryRepository, "create", boom)

        response = self._patch_status(application, "IN_REVIEW")

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        application.refresh_from_db()
        assert application.status == "RECEIVED"
        assert ApplicationStatusHistory.objects.filter(
            application=application
        ).count() == 0

    def test_full_flow_publish_apply_to_accepted_with_history(self):
        # 1. Company creates and publishes an offer through the API.
        self._auth(self.company_user)
        payload = {
            "title": "Full Flow Intern",
            "description": "End to end",
            "type": "STAGE",
            "duration_months": 6,
            "wilaya": "Alger",
            "is_remote": False,
            "deadline": (date.today() + timedelta(days=30)).isoformat(),
            "is_restricted": False,
            "skill_ids": [str(self.skill1.id), str(self.skill2.id)],
            "university_ids": [],
        }
        create_response = self.client.post(
            "/api/v1/companies/me/offers", payload, format="json"
        )
        assert create_response.status_code == status.HTTP_201_CREATED
        offer_id = create_response.data["id"]

        publish_response = self.client.post(
            f"/api/v1/companies/me/offers/{offer_id}/publish"
        )
        assert publish_response.status_code == status.HTTP_200_OK
        assert publish_response.data["status"] == "PUBLISHED"

        # 2. Student applies.
        self._auth(self.student_user)
        apply_response = self.client.post(
            f"/api/v1/offers/{offer_id}/apply",
            {"cover_letter": "Pick me"},
            format="json",
        )
        assert apply_response.status_code == status.HTTP_201_CREATED
        application_id = apply_response.data["id"]
        assert apply_response.data["status"] == "RECEIVED"

        # 3. Company moves RECEIVED -> IN_REVIEW -> INTERVIEW -> ACCEPTED.
        self._auth(self.company_user)
        for target, note in [
            ("IN_REVIEW", "Reviewing"),
            ("INTERVIEW", "Interview scheduled"),
            ("ACCEPTED", "Welcome!"),
        ]:
            response = self.client.patch(
                f"/api/v1/applications/{application_id}/status",
                {"status": target, "note": note},
                format="json",
            )
            assert response.status_code == status.HTTP_200_OK
            assert response.data["status"] == target

        # 4. Student reads the application with full history.
        self._auth(self.student_user)
        detail = self.client.get(f"/api/v1/applications/{application_id}")
        assert detail.status_code == status.HTTP_200_OK
        assert detail.data["status"] == "ACCEPTED"
        history = detail.data["history"]
        assert len(history) == 4
        transitions = {(row["from_status"], row["to_status"]) for row in history}
        assert transitions == {
            ("", "RECEIVED"),
            ("RECEIVED", "IN_REVIEW"),
            ("IN_REVIEW", "INTERVIEW"),
            ("INTERVIEW", "ACCEPTED"),
        }

    # ------------------------------------------------------------------
    # List / detail / candidate endpoints and security
    # ------------------------------------------------------------------

    def test_my_applications_list_is_paginated_and_scoped(self):
        offer1 = self._make_offer(title="Offer 1")
        offer2 = self._make_offer(title="Offer 2")
        offer3 = self._make_offer(title="Offer 3")
        self._make_application(offer=offer1)
        self._make_application(offer=offer2)
        self._make_application(offer=offer3)
        # Another student's application must not appear.
        self._make_application(student_user=self.student_user2, offer=offer1)

        self._auth(self.student_user)
        response = self.client.get("/api/v1/applications/me?page_size=2")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["count"] == 3
        assert len(response.data["results"]) == 2
        assert response.data["next"] is not None

    def test_my_applications_company_forbidden_student_only(self):
        self._auth(self.company_user)
        response = self.client.get("/api/v1/applications/me")
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_my_applications_anonymous_401(self):
        response = self.client.get("/api/v1/applications/me")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_detail_accessible_by_owner_student_and_offer_company(self):
        offer = self._make_offer()
        application = self._make_application(offer=offer)

        self._auth(self.student_user)
        response = self.client.get(f"/api/v1/applications/{application.id}")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["id"] == str(application.id)
        assert "history" in response.data

        self._auth(self.company_user)
        response = self.client.get(f"/api/v1/applications/{application.id}")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["offer"]["id"] == str(offer.id)

    def test_student_b_cannot_read_student_a_application(self):
        offer = self._make_offer()
        application = self._make_application(offer=offer)

        self._auth(self.student_user2)
        detail = self.client.get(f"/api/v1/applications/{application.id}")
        assert detail.status_code == status.HTTP_404_NOT_FOUND
        candidate = self.client.get(
            f"/api/v1/applications/{application.id}/candidate"
        )
        assert candidate.status_code == status.HTTP_404_NOT_FOUND

        # Also cannot change its status.
        patch = self._patch_status(application, "IN_REVIEW")
        assert patch.status_code == status.HTTP_403_FORBIDDEN

    def test_company_b_cannot_see_or_change_company_a_applications(self):
        offer = self._make_offer(company=self.company)
        application = self._make_application(offer=offer)

        self._auth(self.company_user2)
        detail = self.client.get(f"/api/v1/applications/{application.id}")
        assert detail.status_code == status.HTTP_404_NOT_FOUND
        candidate = self.client.get(
            f"/api/v1/applications/{application.id}/candidate"
        )
        assert candidate.status_code == status.HTTP_404_NOT_FOUND

        patch = self._patch_status(application, "IN_REVIEW")
        assert patch.status_code == status.HTTP_403_FORBIDDEN
        application.refresh_from_db()
        assert application.status == "RECEIVED"

        listed = self.client.get(
            f"/api/v1/companies/me/offers/{offer.id}/applications"
        )
        assert listed.status_code == status.HTTP_404_NOT_FOUND

    def test_candidate_endpoint_returns_profile_skills_and_cv(self):
        offer = self._make_offer()
        application = self._make_application(offer=offer)
        CVEducation.objects.create(
            student=self.student_profile,
            institution="USTHB",
            degree="Licence",
            field="Computer Science",
            start_date=date(2020, 9, 1),
        )
        CVExperience.objects.create(
            student=self.student_profile,
            title="Intern",
            organization="Acme",
            start_date=date(2023, 6, 1),
        )
        CVProject.objects.create(
            student=self.student_profile,
            title="Project X",
            description="Desc",
        )
        CVLanguage.objects.create(
            student=self.student_profile, name="English", level="C1"
        )

        self._auth(self.company_user)
        response = self.client.get(
            f"/api/v1/applications/{application.id}/candidate"
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.data["student"]["email"] == "student@test.com"
        assert response.data["profile"]["first_name"] == "Amina"
        assert response.data["profile"]["university"]["code"] == "UALGER"
        assert [s["name"] for s in response.data["skills"]] == ["Python"]
        cv = response.data["cv"]
        assert len(cv["educations"]) == 1
        assert len(cv["experiences"]) == 1
        assert len(cv["projects"]) == 1
        assert len(cv["languages"]) == 1

    def test_company_offer_applications_sorted_score_desc_nulls_last(self):
        offer = self._make_offer()
        other = self._make_offer(company=self.company2)
        extra_student = User.objects.create_user(
            email="extra@test.com", password="pass1234", role=UserRole.STUDENT
        )
        self._make_application(
            student_user=self.student_user,
            offer=offer,
            match_score=Decimal("50.00"),
        )
        self._make_application(
            student_user=self.student_user2,
            offer=offer,
            match_score=None,
        )
        self._make_application(
            student_user=self.student_user3,
            offer=offer,
            match_score=Decimal("90.00"),
        )
        # Another company's offer application must not be returned.
        self._make_application(student_user=extra_student, offer=other)

        self._auth(self.company_user)
        response = self.client.get(
            f"/api/v1/companies/me/offers/{offer.id}/applications"
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.data["count"] == 3
        scores = [
            None if item["match_score"] is None else Decimal(str(item["match_score"]))
            for item in response.data["results"]
        ]
        assert scores == [Decimal("90.00"), Decimal("50.00"), None]

    def test_company_offer_applications_filter_by_status(self):
        offer = self._make_offer()
        self._make_application(
            student_user=self.student_user, offer=offer, status_value="RECEIVED"
        )
        self._make_application(
            student_user=self.student_user2, offer=offer, status_value="REJECTED"
        )

        self._auth(self.company_user)
        response = self.client.get(
            f"/api/v1/companies/me/offers/{offer.id}/applications?status=REJECTED"
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.data["count"] == 1
        assert response.data["results"][0]["status"] == "REJECTED"

    def test_company_offer_applications_student_forbidden(self):
        offer = self._make_offer()
        self._auth(self.student_user)
        response = self.client.get(
            f"/api/v1/companies/me/offers/{offer.id}/applications"
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_company_offer_applications_anonymous_401(self):
        offer = self._make_offer()
        response = self.client.get(
            f"/api/v1/companies/me/offers/{offer.id}/applications"
        )
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_anonymous_detail_and_status_return_401(self):
        offer = self._make_offer()
        application = self._make_application(offer=offer)
        assert (
            self.client.get(f"/api/v1/applications/{application.id}").status_code
            == status.HTTP_401_UNAUTHORIZED
        )
        assert (
            self.client.get(
                f"/api/v1/applications/{application.id}/candidate"
            ).status_code
            == status.HTTP_401_UNAUTHORIZED
        )
        assert self._patch_status(application, "IN_REVIEW").status_code == 401

    # ------------------------------------------------------------------
    # Snapshots and query counts
    # ------------------------------------------------------------------

    def test_match_score_snapshot_unchanged_after_student_edits_skills(self):
        offer = self._make_offer()  # Python 80 + Django 70
        self._auth(self.student_user)
        apply_response = self._apply(offer)
        assert apply_response.status_code == status.HTTP_201_CREATED
        application_id = apply_response.data["id"]
        assert Decimal(str(apply_response.data["match_score"])) == Decimal("53.33")

        # Student adds Django: their score for the offer would now be 100.
        skills_response = self.client.put(
            "/api/v1/students/me/skills",
            {"skill_ids": [str(self.skill1.id), str(self.skill2.id)]},
            format="json",
        )
        assert skills_response.status_code == status.HTTP_200_OK

        detail = self.client.get(f"/api/v1/applications/{application_id}")
        assert detail.status_code == status.HTTP_200_OK
        assert Decimal(str(detail.data["match_score"])) == Decimal("53.33")
        application = Application.objects.get(id=application_id)
        assert application.match_score == Decimal("53.33")

    def test_my_applications_query_count_is_constant(self):
        offer1 = self._make_offer()
        self._make_application(offer=offer1)

        self._auth(self.student_user)
        with CaptureQueriesContext(connection) as first:
            response = self.client.get("/api/v1/applications/me")
        assert response.status_code == status.HTTP_200_OK

        # Add more applications; the number of queries must not grow.
        for i in range(3):
            offer = self._make_offer(title=f"Extra {i}")
            self._make_application(offer=offer)

        with CaptureQueriesContext(connection) as second:
            response = self.client.get("/api/v1/applications/me")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["count"] == 4
        assert len(second) == len(first)
        assert len(second) <= 10

    def test_detail_query_count_is_constant_with_history(self):
        offer = self._make_offer()
        application = self._make_application(offer=offer)

        self._auth(self.company_user)
        with CaptureQueriesContext(connection) as first:
            response = self.client.get(f"/api/v1/applications/{application.id}")
        assert response.status_code == status.HTTP_200_OK

        # Add several history rows; queries must stay constant.
        for _ in range(3):
            ApplicationStatusHistoryRepository.create(
                application=application,
                from_status="RECEIVED",
                to_status="IN_REVIEW",
                changed_by=self.company_user,
                note="x",
            )

        with CaptureQueriesContext(connection) as second:
            response = self.client.get(f"/api/v1/applications/{application.id}")
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["history"]) == 3
        assert len(second) == len(first)
