"""Student admin for DZ-StageTrack."""

from django.contrib import admin

from apps.students.models import (
    CVEducation,
    CVExperience,
    CVLanguage,
    CVProject,
    StudentProfile,
    StudentSkill,
)


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    """Admin for StudentProfile."""

    list_display = (
        "user",
        "first_name",
        "last_name",
        "university",
        "specialty",
        "level",
        "graduation_year",
    )
    list_filter = ("level", "university", "specialty", "graduation_year")
    search_fields = ("user__email", "first_name", "last_name", "github_username")
    raw_id_fields = ("user", "university", "specialty")
    readonly_fields = ("github_synced_at", "created_at", "updated_at")


@admin.register(StudentSkill)
class StudentSkillAdmin(admin.ModelAdmin):
    """Admin for StudentSkill."""

    list_display = ("student", "skill")
    list_filter = ("skill__category",)
    search_fields = ("student__user__email", "skill__name")
    raw_id_fields = ("student", "skill")


@admin.register(CVEducation)
class CVEducationAdmin(admin.ModelAdmin):
    """Admin for CVEducation."""

    list_display = (
        "student",
        "institution",
        "degree",
        "field",
        "start_date",
        "end_date",
    )
    list_filter = ("institution", "degree")
    search_fields = ("student__user__email", "institution", "degree", "field")
    raw_id_fields = ("student",)


@admin.register(CVExperience)
class CVExperienceAdmin(admin.ModelAdmin):
    """Admin for CVExperience."""

    list_display = ("student", "title", "organization", "start_date", "end_date")
    list_filter = ("organization",)
    search_fields = ("student__user__email", "title", "organization")
    raw_id_fields = ("student",)


@admin.register(CVProject)
class CVProjectAdmin(admin.ModelAdmin):
    """Admin for CVProject."""

    list_display = ("student", "title", "created_at")
    search_fields = ("student__user__email", "title")
    raw_id_fields = ("student",)


@admin.register(CVLanguage)
class CVLanguageAdmin(admin.ModelAdmin):
    """Admin for CVLanguage."""

    list_display = ("student", "name", "level")
    list_filter = ("level",)
    search_fields = ("student__user__email", "name")
    raw_id_fields = ("student",)
