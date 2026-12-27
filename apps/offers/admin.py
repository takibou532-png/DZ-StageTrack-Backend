"""Admin configuration for offers app."""

from django.contrib import admin

from apps.offers.models import InternshipOffer, OfferAllowedUniversity, OfferSkill


@admin.register(InternshipOffer)
class InternshipOfferAdmin(admin.ModelAdmin):
    """Admin for InternshipOffer."""

    list_display = [
        "title",
        "company",
        "type",
        "status",
        "wilaya",
        "is_remote",
        "deadline",
        "is_restricted",
        "created_at",
    ]
    list_filter = ["status", "type", "is_remote", "is_restricted", "wilaya", "deadline"]
    search_fields = ["title", "description", "company__name", "wilaya"]
    readonly_fields = ["id", "created_at", "updated_at", "company"]
    autocomplete_fields = ["company"]

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related("company")
            .prefetch_related("offer_skills__skill", "allowed_universities__university")
        )


@admin.register(OfferSkill)
class OfferSkillAdmin(admin.ModelAdmin):
    """Admin for OfferSkill."""

    list_display = ["offer", "skill"]
    list_filter = ["skill__category"]
    search_fields = ["offer__title", "skill__name"]
    autocomplete_fields = ["offer", "skill"]


@admin.register(OfferAllowedUniversity)
class OfferAllowedUniversityAdmin(admin.ModelAdmin):
    """Admin for OfferAllowedUniversity."""

    list_display = ["offer", "university"]
    list_filter = ["university__wilaya"]
    search_fields = ["offer__title", "university__name"]
    autocomplete_fields = ["offer", "university"]
