"""Matching services for DZ-StageTrack.

Business logic for matching app.
"""

from apps.matching.scoring import calculate_match_score, rank_offers_for_student
from apps.offers.repositories import InternshipOfferRepository, OfferAllowedUniversityRepository, OfferSkillRepository
from apps.students.services import StudentProfileService


class InternshipOfferService:
    """Service for InternshipOffer operations."""

    @staticmethod
    def get_offer_detail(offer_id: str, user) -> InternshipOffer | None:
        """Get offer detail for company or student."""
        from apps.accounts.models import UserRole
        from apps.companies.models import CompanyProfile
        from apps.students.models import StudentProfile

        if user.role == UserRole.COMPANY:
            try:
                company = CompanyProfile.objects.get(user=user)
            except CompanyProfile.DoesNotExist:
                return None
            return InternshipOfferRepository.get_by_id_for_company(offer_id, company)

        if user.role == UserRole.STUDENT:
            try:
                student_profile = StudentProfileService.get_or_create_profile(str(request.user.id))
            except Exception:
                return None
            return InternshipOfferService.get_visible_offer_for_student(offer_id, student_profile)

        return None

    @staticmethod
    def get_visible_offer_for_student(offer_id: str, student_profile) -> InternshipOffer | None:
        """Get offer if visible to student (PUBLISHED, not expired, visible)."""
        today = timezone.localdate()
        offer = InternshipOfferRepository.get_by_id(offer_id)
        if not offer:
            return None

        # Check if PUBLISHED
        if offer.status != InternshipOffer.Status.PUBLISHED:
            return None

        # Check if expired
        if offer.deadline < today:
            return None

        # Check visibility
        if offer.is_restricted:
            if not student_profile.university_id:
                return None
            if not offer.allowed_universities.filter(
                university_id=student_profile.university_id
            ).exists():
                return None

        return offer

    @staticmethod
    def create_offer(company, **fields) -> InternshipOffer:
        """Create a new offer (always DRAFT)."""
        # Force DRAFT status
        fields["status"] = InternshipOffer.Status.DRAFT
        return InternshipOfferRepository.create(company, **fields)

    @staticmethod
    def update_offer(offer: InternshipOffer, **fields) -> InternshipOffer:
        """Update an offer (only DRAFT or PUBLISHED)."""
        if offer.status == InternshipOffer.Status.CLOSED:
            raise InvalidTransition(details={"status": "Cannot edit a closed offer."})

        # status can only be changed via publish/close
        fields.pop("status", None)
        # company cannot be changed
        fields.pop("company", None)

        # Determine effective is_restricted value (new value if provided, else current)
        is_restricted = fields.get("is_restricted", offer.is_restricted)

        # Handle skill_ids
        skill_ids = fields.pop("skill_ids", None)
        if skill_ids is not None:
            OfferSkillRepository.replace_skills(offer, skill_ids)

        # Handle university_ids
        university_ids = fields.pop("university_ids", None)
        if university_ids is not None:
            if is_restricted:
                OfferAllowedUniversityRepository.replace_universities(
                    offer, university_ids
                )
            else:
                OfferAllowedUniversityRepository.clear_universities(offer)

        return InternshipOfferRepository.update(offer, **fields)

    @staticmethod
    def delete_offer(offer: InternshipOffer) -> None:
        """Delete an offer (only DRAFT)."""
        if offer.status != InternshipOffer.Status.DRAFT:
            raise InvalidTransition(
                details={"status": "Only draft offers can be deleted."}
            )
        InternshipOfferRepository.delete(offer)

    @staticmethod
    def publish_offer(offer: InternshipOffer) -> InternshipOffer:
        """Publish an offer (DRAFT -> PUBLISHED)."""
        if offer.status != InternshipOffer.Status.DRAFT:
            raise InvalidTransition(
                details={"status": "Only draft offers can be published."}
            )

        # Validate publish requirements
        missing = []

        # Company name must be set
        if not offer.company.name or not offer.company.name.strip():
            missing.append("company name")

        # Title required
        if not offer.title or not offer.title.strip():
            missing.append("title")

        # Description required
        if not offer.description or not offer.description.strip():
            missing.append("description")

        # Deadline today or later
        today = timezone.localdate()
        if offer.deadline < today:
            missing.append("deadline must be today or later")

        # If restricted, at least one allowed university
        if offer.is_restricted:
            if not offer.allowed_universities.exists():
                missing.append("at least one allowed university")

        if missing:
            raise BusinessRuleViolation(
                detail="Offer cannot be published.",
                details={"missing": missing},
            )

        offer.status = InternshipOffer.Status.PUBLISHED
        offer.save(update_fields=["status"])
        return offer

    @staticmethod
    def close_offer(offer: InternshipOffer) -> InternshipOffer:
        """Close an offer (PUBLISHED -> CLOSED)."""
        if offer.status != InternshipOffer.Status.PUBLISHED:
            raise InvalidTransition(
                details={"status": "Only published offers can be closed."}
            )

        offer.status = InternshipOffer.Status.CLOSED
        offer.save(update_fields=["status"])
        return offer

    @staticmethod
    def list_for_company(company, status_filter: str | None = None):
        """List offers for a company."""
        return InternshipOfferRepository.list_for_company(company, status_filter)

    @staticmethod
    def list_for_student(student_profile, **filters):
        """List offers visible to a student."""
        return InternshipOfferRepository.list_for_student(
            student_profile=student_profile, **filters
        )

    @staticmethod
    def get_match_score(student_skill_ids: Set[str], offer: dict) -> Optional[Decimal]:
        """Calculate match score for a student and offer."""
        # Extract offer's skills as (skill_id, points) tuples
        offer_skills = []
        if 'skills' in offer and isinstance(offer['skills'], list):
            for skill_data in offer['skills']:
                # Assuming skill_data has 'skill_id' and 'points' fields
                skill_id = str(skill_data['skill_id'])
                points = skill_data['points']
                offer_skills.append((skill_id, points))

        return calculate_match_score(student_skill_ids, offer_skills)

    @staticmethod
    def get_student_skill_ids(student_profile) -> Set[str]:
        """Extract student's skill IDs from profile."""
        student_skill_ids = set()
        if 'skills' in student_profile and isinstance(student_profile['skills'], list):
            student_skill_ids = {str(skill['skill_id']) for skill in student_profile['skills']}
        return student_skill_ids