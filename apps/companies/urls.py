"""Company URLs for DZ-StageTrack."""

from django.urls import path

from apps.companies.views import CompanyProfileView

urlpatterns = [
    # Company Profile
    path("me", CompanyProfileView.as_view(), name="company-profile"),
]
