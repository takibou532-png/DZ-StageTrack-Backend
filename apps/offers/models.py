"""Offer models for DZ-StageTrack."""

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.catalog.models import Skill, University
from apps.core.models import BaseModel


class InternshipOffer(BaseModel):
    """Internship offer posted by a company."""

    class Type(models.TextChoices):
        STAGE = "STAGE", _("Stage")
        PFE = "PFE", _("PFE")

    class Status(models.TextChoices):
        DRAFT = "DRAFT", _("Draft")
        PUBLISHED = "PUBLISHED", _("Published")
        CLOSED = "CLOSED", _("Closed")

    company = models.ForeignKey(
        "companies.CompanyProfile",
        on_delete=models.CASCADE,
        related_name="offers",
        verbose_name=_("company"),
    )
    title = models.CharField(_("title"), max_length=200)
    description = models.TextField(_("description"))
    type = models.CharField(
        _("type"),
        max_length=10,
        choices=Type.choices,
    )
    duration_months = models.IntegerField(
        _("duration (months)"),
        validators=[MinValueValidator(1), MaxValueValidator(12)],
    )
    wilaya = models.CharField(_("wilaya"), max_length=100)
    is_remote = models.BooleanField(_("remote"), default=False)
    deadline = models.DateField(_("deadline"))
    status = models.CharField(
        _("status"),
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    is_restricted = models.BooleanField(_("restricted"), default=False)

    class Meta:
        verbose_name = _("internship offer")
        verbose_name_plural = _("internship offers")
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["status", "deadline"], name="offer_status_deadline_idx"
            ),
            models.Index(fields=["company"], name="offer_company_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.company.name})"


class OfferSkill(BaseModel):
    """Skill required for an offer."""

    offer = models.ForeignKey(
        InternshipOffer,
        on_delete=models.CASCADE,
        related_name="offer_skills",
        verbose_name=_("offer"),
    )
    skill = models.ForeignKey(
        Skill,
        on_delete=models.PROTECT,
        related_name="offer_skills",
        verbose_name=_("skill"),
    )

    class Meta:
        verbose_name = _("offer skill")
        verbose_name_plural = _("offer skills")
        constraints = [
            models.UniqueConstraint(
                fields=["offer", "skill"],
                name="unique_offer_skill",
                violation_error_message=_(
                    "This skill is already required for this offer."
                ),
            ),
        ]
        ordering = ["skill__name"]

    def __str__(self) -> str:
        return f"{self.offer} - {self.skill}"


class OfferAllowedUniversity(BaseModel):
    """University allowed to apply to a restricted offer."""

    offer = models.ForeignKey(
        InternshipOffer,
        on_delete=models.CASCADE,
        related_name="allowed_universities",
        verbose_name=_("offer"),
    )
    university = models.ForeignKey(
        University,
        on_delete=models.PROTECT,
        related_name="allowed_offers",
        verbose_name=_("university"),
    )

    class Meta:
        verbose_name = _("offer allowed university")
        verbose_name_plural = _("offer allowed universities")
        constraints = [
            models.UniqueConstraint(
                fields=["offer", "university"],
                name="unique_offer_allowed_university",
                violation_error_message=_(
                    "This university is already allowed for this offer."
                ),
            ),
        ]
        ordering = ["university__name"]

    def __str__(self) -> str:
        return f"{self.offer} - {self.university}"
