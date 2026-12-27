"""Applications URLs for DZ-StageTrack."""

from django.urls import path

from apps.applications.views import (
    ApplicationCandidateView,
    ApplyOfferView,
    CompanyOfferApplicationsView,
    ListMyApplicationsView,
    RetrieveApplicationView,
    StatusUpdateView,
)

urlpatterns = [
    # Student: apply to an offer
    path(
        "offers/<uuid:offer_id>/apply",
        ApplyOfferView.as_view(),
        name="application-apply",
    ),
    # Student: my applications
    path(
        "applications/me",
        ListMyApplicationsView.as_view(),
        name="application-me",
    ),
    # Student (own) or company (own offer)
    path(
        "applications/<uuid:application_id>",
        RetrieveApplicationView.as_view(),
        name="application-detail",
    ),
    path(
        "applications/<uuid:application_id>/candidate",
        ApplicationCandidateView.as_view(),
        name="application-candidate",
    ),
    # Status change (student owner or company owning the offer)
    path(
        "applications/<uuid:application_id>/status",
        StatusUpdateView.as_view(),
        name="application-status",
    ),
    # Company: applications for one of its offers
    path(
        "companies/me/offers/<uuid:offer_id>/applications",
        CompanyOfferApplicationsView.as_view(),
        name="company-offer-applications",
    ),
]
