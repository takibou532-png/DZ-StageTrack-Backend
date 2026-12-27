"""
Core URLs for DZ-StageTrack.

Exposes health check endpoint.
"""

from django.urls import path

from apps.core.views import HealthView

urlpatterns = [
    path("health", HealthView.as_view(), name="health"),
]
