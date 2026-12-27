"""Catalog models for DZ-StageTrack.

Models for University, Specialty, Skill (each skill has a fixed integer points).
"""

import re

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

from apps.core.models import BaseModel


def normalize_skill_name(name: str) -> str:
    """Normalize a skill name to a slug.

    Handles special cases that slugify doesn't handle well:
    - "++" -> "pp" (C++ -> cpp)
    - "#" -> "sharp" (C# -> csharp)
    - leading "." -> "dot" (.NET -> dotnet)
    - collapses extra spaces

    Args:
        name: The skill name to normalize

    Returns:
        Normalized slug string
    """
    # Strip and collapse multiple spaces
    normalized = re.sub(r"\s+", " ", name.strip())

    # Handle special prefixes and symbols before slugifying
    # Map "++" to "pp"
    normalized = normalized.replace("++", "pp")
    # Map "#" to "sharp"
    normalized = normalized.replace("#", "sharp")
    # Map leading "." to "dot"
    if normalized.startswith("."):
        normalized = "dot" + normalized[1:]

    # Now slugify
    slug = slugify(normalized)

    return slug


class University(BaseModel):
    """University model for Algerian universities."""

    name = models.CharField(
        _("name"),
        max_length=200,
        unique=True,
        help_text=_("University name (unique, case-insensitive)."),
    )
    code = models.CharField(
        _("code"),
        max_length=20,
        unique=True,
        help_text=_("Unique uppercase code for the university."),
    )
    wilaya = models.CharField(
        _("wilaya"),
        max_length=100,
        help_text=_("Algerian wilaya (province) where the university is located."),
    )
    is_partner = models.BooleanField(
        _("partner"),
        default=False,
        help_text=_("Whether this university is a partner institution."),
    )

    class Meta:
        verbose_name = _("university")
        verbose_name_plural = _("universities")
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["name"],
                name="unique_university_name_case_insensitive",
                violation_error_message=_(
                    "A university with this name already exists."
                ),
            ),
        ]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        """Normalize code to uppercase before saving."""
        if self.code:
            self.code = self.code.strip().upper()
        super().save(*args, **kwargs)


class Specialty(BaseModel):
    """Specialty model for academic specialties."""

    name = models.CharField(
        _("name"),
        max_length=200,
        unique=True,
        help_text=_("Specialty name (unique)."),
    )
    code = models.CharField(
        _("code"),
        max_length=20,
        unique=True,
        help_text=_("Unique uppercase code for the specialty."),
    )
    domain = models.CharField(
        _("domain"),
        max_length=100,
        help_text=_("Academic domain of the specialty."),
    )

    class Meta:
        verbose_name = _("specialty")
        verbose_name_plural = _("specialties")
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["name"],
                name="unique_specialty_name_case_insensitive",
                violation_error_message=_("A specialty with this name already exists."),
            ),
        ]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        """Normalize code to uppercase before saving."""
        if self.code:
            self.code = self.code.strip().upper()
        super().save(*args, **kwargs)


class Skill(BaseModel):
    """Skill model with points for matching algorithm."""

    name = models.CharField(
        _("name"),
        max_length=200,
        unique=True,
        help_text=_("Skill name (unique, case-insensitive)."),
    )
    slug = models.SlugField(
        _("slug"),
        max_length=220,
        unique=True,
        db_index=True,
        help_text=_("Normalized slug for the skill (auto-generated from name)."),
    )
    category = models.CharField(
        _("category"),
        max_length=100,
        help_text=_("Skill category (e.g., Programming, Languages, Frameworks)."),
    )
    points = models.IntegerField(
        _("points"),
        validators=[MinValueValidator(1), MaxValueValidator(100)],
        help_text=_("Skill points for matching (1-100)."),
    )

    class Meta:
        verbose_name = _("skill")
        verbose_name_plural = _("skills")
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                check=models.Q(points__gte=1) & models.Q(points__lte=100),
                name="skill_points_range",
                violation_error_message=_("Skill points must be between 1 and 100."),
            ),
            models.UniqueConstraint(
                fields=["name"],
                name="unique_skill_name_case_insensitive",
                violation_error_message=_("A skill with this name already exists."),
            ),
        ]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        """Auto-generate slug from name if not provided."""
        if not self.slug:
            self.slug = normalize_skill_name(self.name)
        super().save(*args, **kwargs)
