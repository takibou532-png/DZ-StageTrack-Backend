"""Integrations models for DZ-StageTrack.

Models for external service integrations (GitHub snapshots).
"""

from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.core.models import BaseModel
from apps.students.models import StudentProfile


class GithubSnapshot(BaseModel):
    """Cached GitHub data for a student profile."""

    student = models.OneToOneField(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="github_snapshot",
        verbose_name=_("student"),
    )
    repos = models.JSONField(_("repositories"), default=list)
    top_languages = models.JSONField(_("top languages"), default=list)
    fetched_at = models.DateTimeField(_("fetched at"))
    etag = models.CharField(_("ETag"), max_length=255, blank=True, default="")

    class Meta:
        verbose_name = _("GitHub snapshot")
        verbose_name_plural = _("GitHub snapshots")
        ordering = ["-fetched_at"]

    def __str__(self) -> str:
        return f"GitHub snapshot ({self.student})"
