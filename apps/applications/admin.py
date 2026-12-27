"""Applications admin for DZ-StageTrack."""

from django.contrib import admin

from apps.applications.models import Application, ApplicationStatusHistory


class ApplicationStatusHistoryInline(admin.TabularInline):
    """Inline history rows on the application admin."""

    model = ApplicationStatusHistory
    extra = 0
    readonly_fields = ("from_status", "to_status", "changed_by", "note", "created_at")
    can_delete = False


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    """Admin for Application."""

    list_display = (
        "id",
        "student",
        "offer",
        "status",
        "match_score",
        "created_at",
    )
    list_filter = ("status",)
    search_fields = ("student__email", "offer__title")
    raw_id_fields = ("student", "offer")
    readonly_fields = ("created_at", "updated_at")
    inlines = [ApplicationStatusHistoryInline]


@admin.register(ApplicationStatusHistory)
class ApplicationStatusHistoryAdmin(admin.ModelAdmin):
    """Admin for ApplicationStatusHistory."""

    list_display = (
        "id",
        "application",
        "from_status",
        "to_status",
        "changed_by",
        "created_at",
    )
    list_filter = ("from_status", "to_status")
    search_fields = ("application__id", "changed_by__email")
    raw_id_fields = ("application", "changed_by")
    readonly_fields = ("created_at", "updated_at")
