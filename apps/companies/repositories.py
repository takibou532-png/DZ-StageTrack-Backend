"""Company repositories for DZ-StageTrack.

All ORM queries for companies app.
"""

from apps.companies.models import CompanyProfile


class CompanyProfileRepository:
    """Repository for CompanyProfile model operations."""

    @staticmethod
    def get_queryset():
        """Get base queryset."""
        return CompanyProfile.objects.all()

    @staticmethod
    def get_by_user_id(user_id: str) -> CompanyProfile | None:
        """Get company profile by user ID."""
        try:
            return CompanyProfile.objects.get(user_id=user_id)
        except CompanyProfile.DoesNotExist:
            return None

    @staticmethod
    def get_or_create_for_user(user_id: str) -> tuple[CompanyProfile, bool]:
        """Get or create company profile for user (safe against duplicates)."""
        return CompanyProfile.objects.get_or_create(user_id=user_id)

    @staticmethod
    def update(profile: CompanyProfile, **fields) -> CompanyProfile:
        """Update company profile fields."""
        for field, value in fields.items():
            setattr(profile, field, value)
        profile.save()
        return profile
