"""
Integration tests for health check endpoint.
"""

import pytest
from django.urls import reverse
from rest_framework import status


@pytest.mark.django_db
class TestHealthEndpoint:
    """Tests for the health check endpoint."""

    def test_health_endpoint_returns_ok(self, api_client):
        """
        Test that GET /api/v1/health returns 200 and {"status": "ok"}.

        No authentication required. No database hit.
        """
        url = reverse("health")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == {"status": "ok"}

    def test_health_endpoint_no_auth_required(self, api_client):
        """
        Test that health endpoint works without authentication.
        """
        url = reverse("health")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
