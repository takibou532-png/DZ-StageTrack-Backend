"""Offer repositories for DZ-StageTrack.

All ORM queries for offers app.
"""

from django.db.models import Prefetch, Q, QuerySet
from django.utils import timezone

from apps.catalog.models import Skill, University
from apps.companies.models import CompanyProfile
from apps.offers.models import InternshipOffer, OfferAllowedUniversity, OfferSkill


class InternshipOfferRepository:
    """Repository for InternshipOffer model operations."""

    @staticmethod
    def get_queryset() -> QuerySet:
        """Get base queryset with select_related for performance."""
        return InternshipOffer.objects.select_related("company").prefetch_related(
            Prefetch(
                "offer_skills",
                queryset=OfferSkill.objects.select_related("skill"),
            ),
            "allowed_universities__university",
        )

    @staticmethod
    def get_queryset_for_list() -> QuerySet:
        """Get queryset for list views with minimal prefetching."""
        return InternshipOffer.objects.select_related("company").prefetch_related(
            Prefetch(
                "offer_skills",
                queryset=OfferSkill.objects.select_related("skill"),
            ),
        )

    @staticmethod
    def get_by_id(offer_id: str) -> InternshipOffer | None:
        """Get offer by ID."""
        try:
            return InternshipOfferRepository.get_queryset().get(id=offer_id)
        except InternshipOffer.DoesNotExist:
            return None

    @staticmethod
    def get_by_id_for_company(
        offer_id: str, company: CompanyProfile
    ) -> InternshipOffer | None:
        """Get offer by ID, ensuring it belongs to the company."""
        try:
            return InternshipOfferRepository.get_queryset().get(
                id=offer_id, company=company
            )
        except InternshipOffer.DoesNotExist:
            return None

    @staticmethod
    def get_for_student_detail(
        offer_id: str, student_profile
    ) -> InternshipOffer | None:
        """Get offer by ID for student detail view."""
        try:
            return InternshipOfferRepository.get_queryset().get(id=offer_id)
        except InternshipOffer.DoesNotExist:
            return None

    @staticmethod
    def create(company: CompanyProfile, **fields) -> InternshipOffer:
        """Create a new offer."""
        return InternshipOffer.objects.create(company=company, **fields)

    @staticmethod
    def update(offer: InternshipOffer, **fields) -> InternshipOffer:
        """Update offer fields."""
        for field, value in fields.items():
            setattr(offer, field, value)
        offer.save()
        return offer

    @staticmethod
    def delete(offer: InternshipOffer) -> None:
        """Delete an offer."""
        offer.delete()

    @staticmethod
    def list_for_company(
        company: CompanyProfile, status_filter: str | None = None
    ) -> QuerySet:
        """List offers for a company, optionally filtered by status."""
        queryset = InternshipOfferRepository.get_queryset_for_list().filter(
            company=company
        )
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        return queryset.order_by("-created_at")

    @staticmethod
    def list_for_student(
        *,
        type_filter: str | None = None,
        wilaya_filter: str | None = None,
        is_remote_filter: bool | None = None,
        search: str | None = None,
        skill_ids: list[str] | None = None,
        student_profile,
    ) -> QuerySet:
        """List offers visible to a student with filters."""
        today = timezone.localdate()
        queryset = InternshipOfferRepository.get_queryset_for_list().filter(
            status=InternshipOffer.Status.PUBLISHED, deadline__gte=today
        )

        # Apply visibility rules
        if student_profile.university_id:
            # Student has university - can see unrestricted + restricted
            # with their university
            queryset = queryset.filter(
                Q(is_restricted=False)
                | Q(
                    is_restricted=True,
                    allowed_universities__university_id=student_profile.university_id,
                )
            ).distinct()
        else:
            # Student has no university - only unrestricted offers
            queryset = queryset.filter(is_restricted=False)

        # Apply filters
        if type_filter:
            queryset = queryset.filter(type=type_filter)
        if wilaya_filter:
            queryset = queryset.filter(wilaya__iexact=wilaya_filter)
        if is_remote_filter is not None:
            queryset = queryset.filter(is_remote=is_remote_filter)
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search)
                | Q(description__icontains=search)
                | Q(company__name__icontains=search)
            )
        if skill_ids:
            queryset = queryset.filter(offer_skills__skill_id__in=skill_ids).distinct()

        return queryset.order_by("-created_at")


class OfferSkillRepository:
    """Repository for OfferSkill model operations."""

    @staticmethod
    def get_queryset(offer: InternshipOffer) -> QuerySet:
        """Get queryset for offer's skills."""
        return OfferSkill.objects.filter(offer=offer).select_related("skill")

    @staticmethod
    def replace_skills(offer: InternshipOffer, skill_ids: list[str]) -> None:
        """Replace all skills for an offer in a single transaction.

        Args:
            offer: Internship offer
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
            OfferSkill.objects.filter(offer=offer).exclude(
                skill_id__in=skill_ids
            ).delete()

            # Get current skill IDs
            current_skill_ids = set(
                OfferSkill.objects.filter(offer=offer).values_list(
                    "skill_id", flat=True
                )
            )

            # Add new skills
            new_skill_ids = set(skill_ids) - current_skill_ids
            for skill_id in new_skill_ids:
                OfferSkill.objects.create(offer=offer, skill_id=skill_id)


class OfferAllowedUniversityRepository:
    """Repository for OfferAllowedUniversity model operations."""

    @staticmethod
    def get_queryset(offer: InternshipOffer) -> QuerySet:
        """Get queryset for offer's allowed universities."""
        return OfferAllowedUniversity.objects.filter(offer=offer).select_related(
            "university"
        )

    @staticmethod
    def replace_universities(offer: InternshipOffer, university_ids: list[str]) -> None:
        """Replace all allowed universities for an offer in a single transaction.

        Args:
            offer: Internship offer
            university_ids: List of university UUIDs

        Raises:
            ValueError: If any university_id is invalid
        """
        from django.db import transaction

        # Validate all university IDs exist
        existing_universities = set(
            University.objects.filter(id__in=university_ids).values_list(
                "id", flat=True
            )
        )
        invalid_ids = set(university_ids) - existing_universities
        if invalid_ids:
            raise ValueError(
                f"Invalid university IDs: {', '.join(str(uid) for uid in invalid_ids)}"
            )

        with transaction.atomic():
            # Delete existing universities not in new list
            OfferAllowedUniversity.objects.filter(offer=offer).exclude(
                university_id__in=university_ids
            ).delete()

            # Get current university IDs
            current_university_ids = set(
                OfferAllowedUniversity.objects.filter(offer=offer).values_list(
                    "university_id", flat=True
                )
            )

            # Add new universities
            new_university_ids = set(university_ids) - current_university_ids
            for university_id in new_university_ids:
                OfferAllowedUniversity.objects.create(
                    offer=offer, university_id=university_id
                )

    @staticmethod
    def clear_universities(offer: InternshipOffer) -> None:
        """Clear all allowed universities for an offer."""
        OfferAllowedUniversity.objects.filter(offer=offer).delete()
