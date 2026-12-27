"""Applications repositories for DZ-StageTrack.

All ORM queries for applications app.
"""

from django.db.models import F, Prefetch, QuerySet

from apps.applications.models import Application, ApplicationStatusHistory
from apps.offers.models import InternshipOffer


class ApplicationRepository:
    """Repository for Application model operations."""

    @staticmethod
    def get_queryset() -> QuerySet:
        """Get base queryset with select_related for performance."""
        return Application.objects.select_related(
            "student", "offer", "offer__company"
        ).prefetch_related(
            Prefetch(
                "history",
                queryset=ApplicationStatusHistory.objects.select_related(
                    "changed_by"
                ),
            )
        )

    @staticmethod
    def get_by_id(application_id: str) -> Application | None:
        """Get application by ID."""
        try:
            return ApplicationRepository.get_queryset().get(id=application_id)
        except Application.DoesNotExist:
            return None

    @staticmethod
    def get_for_student(user) -> QuerySet:
        """Get queryset of the user's applications."""
        return (
            ApplicationRepository.get_queryset()
            .filter(student=user)
            .order_by("-created_at")
        )

    @staticmethod
    def get_by_student_and_offer(student, offer) -> Application | None:
        """Get the application for a given student and offer."""
        try:
            return ApplicationRepository.get_queryset().get(
                student=student, offer=offer
            )
        except Application.DoesNotExist:
            return None

    @staticmethod
    def get_for_offer(offer: InternshipOffer) -> QuerySet:
        """Get queryset of applications for an offer.

        Ordered by match_score descending, nulls last.
        """
        return (
            ApplicationRepository.get_queryset()
            .filter(offer=offer)
            .order_by(F("match_score").desc(nulls_last=True))
        )

    @staticmethod
    def get_for_update(application_id: str) -> Application | None:
        """Get an application row locked for update."""
        try:
            return (
                ApplicationRepository.get_queryset()
                .select_for_update()
                .get(id=application_id)
            )
        except Application.DoesNotExist:
            return None

    @staticmethod
    def create(**fields) -> Application:
        """Create a new application."""
        return Application.objects.create(**fields)

    @staticmethod
    def update(application: Application, **fields) -> Application:
        """Update application fields."""
        for field, value in fields.items():
            setattr(application, field, value)
        application.save()
        return application


class ApplicationStatusHistoryRepository:
    """Repository for ApplicationStatusHistory model operations."""

    @staticmethod
    def create(
        application: Application,
        from_status: str,
        to_status: str,
        changed_by,
        note: str = "",
    ) -> ApplicationStatusHistory:
        """Create a history row."""
        return ApplicationStatusHistory.objects.create(
            application=application,
            from_status=from_status,
            to_status=to_status,
            changed_by=changed_by,
            note=note,
        )
