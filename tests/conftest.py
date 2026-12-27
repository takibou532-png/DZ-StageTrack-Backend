"""
Pytest configuration for DZ-StageTrack.

Provides shared fixtures for tests.
"""

import pytest
from rest_framework.test import APIClient


@pytest.fixture
def api_client() -> APIClient:
    """
    Provide an unauthenticated API client for testing.

    Returns:
        DRF APIClient instance
    """
    return APIClient()
