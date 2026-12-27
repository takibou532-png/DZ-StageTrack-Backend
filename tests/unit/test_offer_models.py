"""Unit tests for offer models."""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from apps.accounts.models import User, UserRole
from apps.catalog.models import Skill, University
from apps.companies.models import CompanyProfile
from apps.offers.models import InternshipOffer, OfferAllowedUniversity, OfferSkill


def create_company_user(email="company@test.com"):
    """Create a company user for testing."""
    return User.objects.create_user(
        email=email, password="pass1234", role=UserRole.COMPANY
    )


def create_student_user(email="student@test.com"):
    """Create a student user for testing."""
    return User.objects.create_user(
        email=email, password="pass1234", role=UserRole.STUDENT
    )


def create_company_profile(user):
    """Create a company profile."""
    return CompanyProfile.objects.create(
        user=user, name="Test Company", sector="Tech", wilaya="Alger"
    )


@pytest.mark.django_db
class TestInternshipOfferModel:
    """Tests for InternshipOffer model."""

    def test_create_offer(self):
        """Test creating an internship offer."""
        user = create_company_user()
        company = create_company_profile(user)
        offer = InternshipOffer.objects.create(
            company=company,
            title="Software Engineer Intern",
            description="Join our team",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            is_remote=False,
            deadline="2025-12-31",
        )
        assert offer.title == "Software Engineer Intern"
        assert offer.status == InternshipOffer.Status.DRAFT
        assert offer.is_restricted is False

    def test_offer_str(self):
        """Test string representation."""
        user = create_company_user()
        company = create_company_profile(user)
        offer = InternshipOffer.objects.create(
            company=company,
            title="Test Offer",
            description="Test",
            type=InternshipOffer.Type.PFE,
            duration_months=3,
            wilaya="Oran",
            deadline="2025-12-31",
        )
        assert str(offer) == "Test Offer (Test Company)"

    def test_duration_months_validators(self):
        """Test duration_months validators."""
        user = create_company_user()
        company = create_company_profile(user)
        # Too short
        offer = InternshipOffer(
            company=company,
            title="Test",
            description="Test",
            type=InternshipOffer.Type.STAGE,
            duration_months=0,
            wilaya="Alger",
            deadline="2025-12-31",
        )
        with pytest.raises(ValidationError):
            offer.full_clean()

        # Too long
        offer = InternshipOffer(
            company=company,
            title="Test",
            description="Test",
            type=InternshipOffer.Type.STAGE,
            duration_months=13,
            wilaya="Alger",
            deadline="2025-12-31",
        )
        with pytest.raises(ValidationError):
            offer.full_clean()

        # Valid
        offer = InternshipOffer(
            company=company,
            title="Test",
            description="Test",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline="2025-12-31",
        )
        offer.full_clean()  # Should not raise

    def test_type_choices(self):
        """Test type choices."""
        user = create_company_user()
        company = create_company_profile(user)
        offer = InternshipOffer.objects.create(
            company=company,
            title="Test",
            description="Test",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline="2025-12-31",
        )
        assert offer.type == "STAGE"

        offer.type = InternshipOffer.Type.PFE
        offer.save()
        assert offer.type == "PFE"

    def test_status_choices(self):
        """Test status choices."""
        user = create_company_user()
        company = create_company_profile(user)
        offer = InternshipOffer.objects.create(
            company=company,
            title="Test",
            description="Test",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline="2025-12-31",
        )
        assert offer.status == InternshipOffer.Status.DRAFT

        offer.status = InternshipOffer.Status.PUBLISHED
        offer.save()
        assert offer.status == InternshipOffer.Status.PUBLISHED

        offer.status = InternshipOffer.Status.CLOSED
        offer.save()
        assert offer.status == InternshipOffer.Status.CLOSED


@pytest.mark.django_db
class TestOfferSkillModel:
    """Tests for OfferSkill model."""

    def test_create_offer_skill(self):
        """Test creating an offer skill."""
        user = create_company_user()
        company = create_company_profile(user)
        offer = InternshipOffer.objects.create(
            company=company,
            title="Test",
            description="Test",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline="2025-12-31",
        )
        skill = Skill.objects.create(name="Python", category="Programming", points=80)
        offer_skill = OfferSkill.objects.create(offer=offer, skill=skill)
        assert offer_skill.offer == offer
        assert offer_skill.skill == skill

    def test_unique_offer_skill_constraint(self):
        """Test unique constraint on offer-skill pair."""
        user = create_company_user()
        company = create_company_profile(user)
        offer = InternshipOffer.objects.create(
            company=company,
            title="Test",
            description="Test",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline="2025-12-31",
        )
        skill = Skill.objects.create(name="Python", category="Programming", points=80)
        OfferSkill.objects.create(offer=offer, skill=skill)
        with pytest.raises(IntegrityError):
            OfferSkill.objects.create(offer=offer, skill=skill)


@pytest.mark.django_db
class TestOfferAllowedUniversityModel:
    """Tests for OfferAllowedUniversity model."""

    def test_create_allowed_university(self):
        """Test creating an allowed university."""
        user = create_company_user()
        company = create_company_profile(user)
        offer = InternshipOffer.objects.create(
            company=company,
            title="Test",
            description="Test",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline="2025-12-31",
        )
        university = University.objects.create(
            name="University of Algiers", code="UALGER", wilaya="Alger", is_partner=True
        )
        allowed = OfferAllowedUniversity.objects.create(
            offer=offer, university=university
        )
        assert allowed.offer == offer
        assert allowed.university == university

    def test_unique_offer_university_constraint(self):
        """Test unique constraint on offer-university pair."""
        user = create_company_user()
        company = create_company_profile(user)
        offer = InternshipOffer.objects.create(
            company=company,
            title="Test",
            description="Test",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline="2025-12-31",
        )
        university = University.objects.create(
            name="University of Algiers", code="UALGER", wilaya="Alger", is_partner=True
        )
        OfferAllowedUniversity.objects.create(offer=offer, university=university)
        with pytest.raises(IntegrityError):
            OfferAllowedUniversity.objects.create(offer=offer, university=university)
