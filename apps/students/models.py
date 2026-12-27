"""Student models for DZ-StageTrack."""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils.translation import gettext_lazy as _

from apps.catalog.models import Specialty, University
from apps.core.models import BaseModel


class StudentProfile(BaseModel):
    """Student profile linked to User."""

    class Level(models.TextChoices):
        L1 = "L1", _("L1")
        L2 = "L2", _("L2")
        L3 = "L3", _("L3")
        M1 = "M1", _("M1")
        M2 = "M2", _("M2")
        ING1 = "ING1", _("ING1")
        ING2 = "ING2", _("ING2")
        ING3 = "ING3", _("ING3")
        ING4 = "ING4", _("ING4")
        ING5 = "ING5", _("ING5")
        DOCTORATE = "DOCTORATE", _("Doctorate")

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="student_profile",
        verbose_name=_("user"),
    )
    first_name = models.CharField(_("first name"), max_length=100, blank=True)
    last_name = models.CharField(_("last name"), max_length=100, blank=True)
    university = models.ForeignKey(
        University,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="students",
        verbose_name=_("university"),
    )
    specialty = models.ForeignKey(
        Specialty,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="students",
        verbose_name=_("specialty"),
    )
    level = models.CharField(
        _("level"),
        max_length=20,
        choices=Level.choices,
        blank=True,
    )
    graduation_year = models.IntegerField(
        _("graduation year"),
        null=True,
        blank=True,
        validators=[
            MinValueValidator(2000),
            MaxValueValidator(2040),
        ],
    )
    phone = models.CharField(
        _("phone"),
        max_length=20,
        blank=True,
        validators=[
            RegexValidator(
                regex=r"^(\+213|0)[567]\d{8}$",
                message=_("Enter a valid Algerian mobile number."),
            )
        ],
    )
    bio = models.TextField(_("bio"), max_length=1000, blank=True)
    github_username = models.CharField(
        _("GitHub username"),
        max_length=100,
        blank=True,
    )
    github_synced_at = models.DateTimeField(
        _("GitHub synced at"),
        null=True,
        blank=True,
    )

    class Meta:
        verbose_name = _("student profile")
        verbose_name_plural = _("student profiles")
        ordering = ["user__email"]

    def __str__(self) -> str:
        return f"{self.user.email} - {self.first_name} {self.last_name}".strip()


class StudentSkill(BaseModel):
    """Student skill (many-to-many through model)."""

    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="skills",
        verbose_name=_("student"),
    )
    skill = models.ForeignKey(
        "catalog.Skill",
        on_delete=models.PROTECT,
        related_name="students",
        verbose_name=_("skill"),
    )

    class Meta:
        verbose_name = _("student skill")
        verbose_name_plural = _("student skills")
        constraints = [
            models.UniqueConstraint(
                fields=["student", "skill"],
                name="unique_student_skill",
                violation_error_message=_(
                    "This skill is already added to the student."
                ),
            ),
        ]
        ordering = ["skill__name"]

    def __str__(self) -> str:
        return f"{self.student} - {self.skill}"


class CVEducation(BaseModel):
    """CV Education entry."""

    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="cv_educations",
        verbose_name=_("student"),
    )
    institution = models.CharField(_("institution"), max_length=200)
    degree = models.CharField(_("degree"), max_length=200)
    field = models.CharField(_("field of study"), max_length=200)
    start_date = models.DateField(_("start date"))
    end_date = models.DateField(_("end date"), null=True, blank=True)
    description = models.TextField(_("description"), blank=True)

    class Meta:
        verbose_name = _("CV education")
        verbose_name_plural = _("CV educations")
        ordering = ["-start_date"]
        constraints = [
            models.CheckConstraint(
                check=models.Q(end_date__gte=models.F("start_date"))
                | models.Q(end_date__isnull=True),
                name="cv_education_date_order",
                violation_error_message=_("End date cannot be before start date."),
            ),
        ]

    def __str__(self) -> str:
        return f"{self.institution} - {self.degree}"


class CVExperience(BaseModel):
    """CV Experience entry."""

    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="cv_experiences",
        verbose_name=_("student"),
    )
    title = models.CharField(_("title"), max_length=200)
    organization = models.CharField(_("organization"), max_length=200)
    start_date = models.DateField(_("start date"))
    end_date = models.DateField(_("end date"), null=True, blank=True)
    description = models.TextField(_("description"), blank=True)

    class Meta:
        verbose_name = _("CV experience")
        verbose_name_plural = _("CV experiences")
        ordering = ["-start_date"]
        constraints = [
            models.CheckConstraint(
                check=models.Q(end_date__gte=models.F("start_date"))
                | models.Q(end_date__isnull=True),
                name="cv_experience_date_order",
                violation_error_message=_("End date cannot be before start date."),
            ),
        ]

    def __str__(self) -> str:
        return f"{self.title} at {self.organization}"


class CVProject(BaseModel):
    """CV Project entry."""

    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="cv_projects",
        verbose_name=_("student"),
    )
    title = models.CharField(_("title"), max_length=200)
    description = models.TextField(_("description"))
    url = models.URLField(_("URL"), blank=True)

    class Meta:
        verbose_name = _("CV project")
        verbose_name_plural = _("CV projects")
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.title


class CVLanguage(BaseModel):
    """CV Language entry."""

    class Level(models.TextChoices):
        A1 = "A1", _("A1")
        A2 = "A2", _("A2")
        B1 = "B1", _("B1")
        B2 = "B2", _("B2")
        C1 = "C1", _("C1")
        C2 = "C2", _("C2")
        NATIVE = "NATIVE", _("Native")

    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="cv_languages",
        verbose_name=_("student"),
    )
    name = models.CharField(_("language name"), max_length=100)
    level = models.CharField(
        _("proficiency level"),
        max_length=10,
        choices=Level.choices,
    )

    class Meta:
        verbose_name = _("CV language")
        verbose_name_plural = _("CV languages")
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "name"],
                name="unique_student_language",
                violation_error_message=_("This language is already added."),
            ),
            models.UniqueConstraint(
                Lower("name"),
                "student",
                name="unique_student_language_case_insensitive",
                violation_error_message=_("This language is already added."),
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.level})"
