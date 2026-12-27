"""Catalog admin for DZ-StageTrack.

Django admin configuration for catalog models.
"""

from django.contrib import admin

from apps.catalog.models import Skill, Specialty, University


@admin.register(University)
class UniversityAdmin(admin.ModelAdmin):
    """Admin configuration for University model."""

    list_display = ("name", "code", "wilaya", "is_partner", "created_at")
    list_filter = ("is_partner", "wilaya", "created_at")
    search_fields = ("name", "code", "wilaya")
    ordering = ("name",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(Specialty)
class SpecialtyAdmin(admin.ModelAdmin):
    """Admin configuration for Specialty model."""

    list_display = ("name", "code", "domain", "created_at")
    list_filter = ("domain", "created_at")
    search_fields = ("name", "code", "domain")
    ordering = ("name",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    """Admin configuration for Skill model."""

    list_display = ("name", "slug", "category", "points", "created_at")
    list_filter = ("category", "created_at")
    search_fields = ("name", "slug", "category")
    ordering = ("name",)
    readonly_fields = ("created_at", "updated_at", "slug")
