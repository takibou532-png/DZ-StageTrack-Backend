"""Company models for DZ-StageTrack."""

from django.conf import settings
from django.core.validators import URLValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.core.models import BaseModel


class CompanyProfile(BaseModel):
    """Company profile linked to User."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="company_profile",
        verbose_name=_("user"),
    )
    name = models.CharField(_("company name"), max_length=200, blank=True)
    sector = models.CharField(_("sector"), max_length=200, blank=True)
    wilaya = models.CharField(_("wilaya"), max_length=100, blank=True)
    description = models.TextField(_("description"), blank=True)
    website = models.URLField(
        _("website"),
        blank=True,
        validators=[URLValidator()],
    )
    logo_url = models.URLField(
        _("logo URL"),
        blank=True,
        validators=[URLValidator()],
        help_text=_("External URL for company logo. No file upload."),
    )
    is_verified = models.BooleanField(
        _("verified"),
        default=False,
        help_text=_("Admin-only field. Not exposed or used by the API."),
    )

    class Meta:
        verbose_name = _("company profile")
        verbose_name_plural = _("company profiles")
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name or self.user.email
