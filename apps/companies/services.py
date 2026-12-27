"""Company services for DZ-StageTrack.

Business logic for companies app.
"""

from apps.companies.models import CompanyProfile
from apps.companies.repositories import CompanyProfileRepository


class CompanyProfileService:
    """Service for CompanyProfile operations."""

    @staticmethod
    def get_or_create_profile(user_id: str) -> CompanyProfile:
        """Get or create company profile for user."""
        profile, _ = CompanyProfileRepository.get_or_create_for_user(user_id)
        return profile

    @staticmethod
    def get_profile(user_id: str) -> CompanyProfile | None:
        """Get company profile by user ID."""
        return CompanyProfileRepository.get_by_user_id(user_id)

    @staticmethod
    def update_profile(profile: CompanyProfile, **fields) -> CompanyProfile:
        """Update company profile.

        Args:
            profile: Company profile to update
            **fields: Fields to update

        Returns:
            Updated profile
        """
        # Filter out read-only fields
        read_only_fields = {"user", "id", "role", "is_verified", "github_synced_at"}
        filtered_fields = {k: v for k, v in fields.items() if k not in read_only_fields}
        return CompanyProfileRepository.update(profile, **filtered_fields)
