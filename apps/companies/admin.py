"""Company admin for DZ-StageTrack."""

from django.contrib import admin

from apps.companies.models import CompanyProfile


@admin.register(CompanyProfile)
class CompanyProfileAdmin(admin.ModelAdmin):
    """Admin for CompanyProfile."""

    list_display = ("user", "name", "sector", "wilaya", "is_verified")
    list_filter = ("is_verified", "sector", "wilaya")
    search_fields = ("user__email", "name", "sector", "wilaya")
    raw_id_fields = ("user",)
    readonly_fields = ("is_verified", "created_at", "updated_at")
