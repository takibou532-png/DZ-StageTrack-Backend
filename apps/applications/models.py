"""Applications models for DZ-StageTrack.

Models for student applications, status tracking.
"""
from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.core.models import BaseModel


class ApplicationStatus(models.TextChoices):
    """Status choices for an application."""

    RECEIVED = "RECEIVED", _("Received")
    IN_REVIEW = "IN_REVIEW", _("In review")
    INTERVIEW = "INTERVIEW", _("Interview")
    ACCEPTED = "ACCEPTED", _("Accepted")
    REJECTED = "REJECTED", _("Rejected")


# Allowed transitions: one table, one place.
# ACCEPTED and REJECTED are final (no outgoing transitions).
TRANSITIONS = {
    ApplicationStatus.RECEIVED: [
        ApplicationStatus.IN_REVIEW,
        ApplicationStatus.REJECTED,
    ],
    ApplicationStatus.IN_REVIEW: [
        ApplicationStatus.INTERVIEW,
        ApplicationStatus.REJECTED,
    ],
    ApplicationStatus.INTERVIEW: [
        ApplicationStatus.ACCEPTED,
        ApplicationStatus.REJECTED,
    ],
    ApplicationStatus.ACCEPTED: [],
    ApplicationStatus.REJECTED: [],
}


class Application(BaseModel):
    """Application of a student to an internship offer."""

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="applications",
        verbose_name=_("student"),
    )
    offer = models.ForeignKey(
        "offers.InternshipOffer",
        on_delete=models.PROTECT,
        related_name="applications",
    )
    status = models.CharField(
        max_length=20,
        choices=ApplicationStatus.choices,
        default=ApplicationStatus.RECEIVED,
    )
    match_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
    )
    cover_letter = models.TextField(blank=True, max_length=3000)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["student", "offer"],
                name="unique_student_offer",
            ),
        ]

    def can_transition_to(self, status: str) -> bool:
        """Return True if `status` is an allowed next status from this one."""
        return status in TRANSITIONS.get(self.status, [])


class ApplicationStatusHistory(BaseModel):
    """History of status changes for an application."""

    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name="history",
    )
    from_status = models.CharField(max_length=20, blank=True, default="")
    to_status = models.CharField(max_length=20)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
    )
    note = models.TextField(blank=True)
