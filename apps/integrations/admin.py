"""Integrations admin for DZ-StageTrack."""

from django.contrib import admin

from apps.integrations.models import GithubSnapshot


@admin.register(GithubSnapshot)
class GithubSnapshotAdmin(admin.ModelAdmin):
    """Admin for GithubSnapshot."""

    list_display = ("student", "fetched_at", "etag", "created_at", "updated_at")
    search_fields = ("student__user__email", "student__github_username")
    raw_id_fields = ("student",)
    readonly_fields = ("created_at", "updated_at")
