"""Unit tests for offer services."""

from datetime import date, timedelta

import pytest

from apps.accounts.models import User, UserRole
from apps.catalog.models import University
from apps.companies.models import CompanyProfile
from apps.core.exceptions import BusinessRuleViolation, InvalidTransition
from apps.offers.models import InternshipOffer
from apps.offers.services import InternshipOfferService
from apps.students.models import StudentProfile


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


def create_company_profile(user, name="Test Company"):
    """Create a company profile."""
    return CompanyProfile.objects.create(
        user=user, name=name, sector="Tech", wilaya="Alger"
    )


def create_student_profile(user, university=None):
    """Create a student profile."""
    return StudentProfile.objects.create(user=user, university=university)


@pytest.mark.django_db
class TestOfferTransitions:
    """Tests for offer state transitions."""

    def setup_method(self):
        self.user = create_company_user()
        self.company = create_company_profile(self.user)
        self.offer = InternshipOffer.objects.create(
            company=self.company,
            title="Test Offer",
            description="Test description",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
        )

    def test_publish_draft_to_published(self):
        """Test DRAFT -> PUBLISHED transition."""
        offer = InternshipOfferService.publish_offer(self.offer)
        assert offer.status == InternshipOffer.Status.PUBLISHED

    def test_publish_published_fails(self):
        """Test PUBLISHED -> PUBLISHED fails."""
        InternshipOfferService.publish_offer(self.offer)
        with pytest.raises(InvalidTransition):
            InternshipOfferService.publish_offer(self.offer)

    def test_publish_closed_fails(self):
        """Test CLOSED -> PUBLISHED fails."""
        InternshipOfferService.publish_offer(self.offer)
        InternshipOfferService.close_offer(self.offer)
        with pytest.raises(InvalidTransition):
            InternshipOfferService.publish_offer(self.offer)

    def test_close_published_to_closed(self):
        """Test PUBLISHED -> CLOSED transition."""
        InternshipOfferService.publish_offer(self.offer)
        offer = InternshipOfferService.close_offer(self.offer)
        assert offer.status == InternshipOffer.Status.CLOSED

    def test_close_draft_fails(self):
        """Test DRAFT -> CLOSED fails."""
        with pytest.raises(InvalidTransition):
            InternshipOfferService.close_offer(self.offer)

    def test_close_closed_fails(self):
        """Test CLOSED -> CLOSED fails."""
        InternshipOfferService.publish_offer(self.offer)
        InternshipOfferService.close_offer(self.offer)
        with pytest.raises(InvalidTransition):
            InternshipOfferService.close_offer(self.offer)

    def test_delete_draft_succeeds(self):
        """Test DRAFT can be deleted."""
        InternshipOfferService.delete_offer(self.offer)
        assert not InternshipOffer.objects.filter(id=self.offer.id).exists()

    def test_delete_published_fails(self):
        """Test PUBLISHED cannot be deleted."""
        InternshipOfferService.publish_offer(self.offer)
        with pytest.raises(InvalidTransition):
            InternshipOfferService.delete_offer(self.offer)

    def test_delete_closed_fails(self):
        """Test CLOSED cannot be deleted."""
        InternshipOfferService.publish_offer(self.offer)
        InternshipOfferService.close_offer(self.offer)
        with pytest.raises(InvalidTransition):
            InternshipOfferService.delete_offer(self.offer)


@pytest.mark.django_db
class TestOfferPublishRequirements:
    """Tests for offer publish requirements."""

    def setup_method(self):
        self.user = create_company_user()
        self.company = create_company_profile(self.user)
        self.university = University.objects.create(
            name="University of Algiers", code="UALGER", wilaya="Alger", is_partner=True
        )

    def test_publish_requires_company_name(self):
        """Test publish fails if company name not set."""
        user_no_name = create_company_user("company_no_name@test.com")
        company_no_name = CompanyProfile.objects.create(
            user=user_no_name, name="", sector="Tech", wilaya="Alger"
        )
        offer = InternshipOffer.objects.create(
            company=company_no_name,
            title="Test",
            description="Test",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
        )
        with pytest.raises(BusinessRuleViolation) as exc:
            InternshipOfferService.publish_offer(offer)
        assert "company name" in exc.value.details["missing"]

    def test_publish_requires_title(self):
        """Test publish fails if title empty."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="",
            description="Test",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
        )
        with pytest.raises(BusinessRuleViolation) as exc:
            InternshipOfferService.publish_offer(offer)
        assert "title" in exc.value.details["missing"]

    def test_publish_requires_description(self):
        """Test publish fails if description empty."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Test",
            description="",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
        )
        with pytest.raises(BusinessRuleViolation) as exc:
            InternshipOfferService.publish_offer(offer)
        assert "description" in exc.value.details["missing"]

    def test_publish_requires_future_deadline(self):
        """Test publish fails if deadline in past."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Test",
            description="Test",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() - timedelta(days=1),
        )
        with pytest.raises(BusinessRuleViolation) as exc:
            InternshipOfferService.publish_offer(offer)
        assert "deadline must be today or later" in exc.value.details["missing"]

    def test_publish_allows_today_deadline(self):
        """Test publish allows deadline today."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Test",
            description="Test",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today(),
        )
        offer = InternshipOfferService.publish_offer(offer)
        assert offer.status == InternshipOffer.Status.PUBLISHED

    def test_publish_restricted_requires_allowed_university(self):
        """Test restricted publish fails without allowed university."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Test",
            description="Test",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            is_restricted=True,
        )
        with pytest.raises(BusinessRuleViolation) as exc:
            InternshipOfferService.publish_offer(offer)
        assert "at least one allowed university" in exc.value.details["missing"]

    def test_publish_restricted_with_allowed_university(self):
        """Test restricted publish succeeds with allowed university."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Test",
            description="Test",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            is_restricted=True,
        )
        offer.allowed_universities.create(university=self.university)
        offer = InternshipOfferService.publish_offer(offer)
        assert offer.status == InternshipOffer.Status.PUBLISHED

    def test_publish_unrestricted_no_university_needed(self):
        """Test unrestricted publish succeeds without university."""
        offer = InternshipOffer.objects.create(
            company=self.company,
            title="Test",
            description="Test",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
            is_restricted=False,
        )
        offer = InternshipOfferService.publish_offer(offer)
        assert offer.status == InternshipOffer.Status.PUBLISHED


@pytest.mark.django_db
class TestOfferVisibility:
    """Tests for offer visibility rules."""

    def setup_method(self):
        self.company_user = create_company_user("company@test.com")
        self.company = create_company_profile(self.company_user)

        self.student_user = create_student_user("student@test.com")
        self.student_no_uni = create_student_profile(self.student_user)

        self.university = University.objects.create(
            name="University of Algiers", code="UALGER", wilaya="Alger", is_partner=True
        )
        self.student_with_uni = create_student_user("student2@test.com")
        self.student_profile = create_student_profile(
            self.student_with_uni, self.university
        )

        self.offer = InternshipOffer.objects.create(
            company=self.company,
            title="Test Offer",
            description="Test description",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Alger",
            deadline=date.today() + timedelta(days=30),
        )

    def test_student_sees_published_unrestricted(self):
        """Student sees unrestricted PUBLISHED offer."""
        InternshipOfferService.publish_offer(self.offer)
        visible = InternshipOfferService.get_visible_offer_for_student(
            str(self.offer.id), self.student_no_uni
        )
        assert visible is not None

    def test_student_sees_published_restricted_with_uni(self):
        """Student with allowed university sees restricted PUBLISHED offer."""
        self.offer.is_restricted = True
        self.offer.save()
        self.offer.allowed_universities.create(university=self.university)
        InternshipOfferService.publish_offer(self.offer)
        visible = InternshipOfferService.get_visible_offer_for_student(
            str(self.offer.id), self.student_profile
        )
        assert visible is not None

    def test_student_cannot_see_restricted_without_uni(self):
        """Student without university cannot see restricted offer."""
        self.offer.is_restricted = True
        self.offer.save()
        self.offer.allowed_universities.create(university=self.university)
        InternshipOfferService.publish_offer(self.offer)
        visible = InternshipOfferService.get_visible_offer_for_student(
            str(self.offer.id), self.student_no_uni
        )
        assert visible is None

    def test_student_cannot_see_restricted_wrong_uni(self):
        """Student with different university cannot see restricted offer."""
        other_uni = University.objects.create(
            name="University of Oran", code="UORAN", wilaya="Oran", is_partner=True
        )
        student_other = create_student_user("student3@test.com")
        student_other_profile = create_student_profile(student_other, other_uni)

        self.offer.is_restricted = True
        self.offer.save()
        self.offer.allowed_universities.create(university=self.university)
        InternshipOfferService.publish_offer(self.offer)
        visible = InternshipOfferService.get_visible_offer_for_student(
            str(self.offer.id), student_other_profile
        )
        assert visible is None

    def test_student_cannot_see_draft(self):
        """Student cannot see DRAFT offer."""
        visible = InternshipOfferService.get_visible_offer_for_student(
            str(self.offer.id), self.student_no_uni
        )
        assert visible is None

    def test_student_cannot_see_closed(self):
        """Student cannot see CLOSED offer."""
        InternshipOfferService.publish_offer(self.offer)
        InternshipOfferService.close_offer(self.offer)
        visible = InternshipOfferService.get_visible_offer_for_student(
            str(self.offer.id), self.student_no_uni
        )
        assert visible is None

    def test_student_cannot_see_expired(self):
        """Student cannot see expired offer."""
        self.offer.deadline = date.today() - timedelta(days=1)
        self.offer.status = InternshipOffer.Status.PUBLISHED
        self.offer.save(update_fields=["deadline", "status"])
        visible = InternshipOfferService.get_visible_offer_for_student(
            str(self.offer.id), self.student_no_uni
        )
        assert visible is None

    def test_company_sees_own_draft(self):
        """Company sees own DRAFT offer."""
        offer = InternshipOfferService.get_offer_detail(
            str(self.offer.id), self.company_user
        )
        assert offer is not None

    def test_company_sees_own_published(self):
        """Company sees own PUBLISHED offer."""
        InternshipOfferService.publish_offer(self.offer)
        offer = InternshipOfferService.get_offer_detail(
            str(self.offer.id), self.company_user
        )
        assert offer is not None

    def test_company_sees_own_closed(self):
        """Company sees own CLOSED offer."""
        InternshipOfferService.publish_offer(self.offer)
        InternshipOfferService.close_offer(self.offer)
        offer = InternshipOfferService.get_offer_detail(
            str(self.offer.id), self.company_user
        )
        assert offer is not None

    def test_company_cannot_see_other_company_offer(self):
        """Company cannot see other company's offer."""
        other_user = create_company_user("other@test.com")
        other_company = create_company_profile(other_user)
        offer = InternshipOffer.objects.create(
            company=other_company,
            title="Other Offer",
            description="Test",
            type=InternshipOffer.Type.STAGE,
            duration_months=6,
            wilaya="Oran",
            deadline=date.today() + timedelta(days=30),
        )
        visible = InternshipOfferService.get_offer_detail(
            str(offer.id), self.company_user
        )
        assert visible is None
