"""
Unit tests for custom exception handler.

Tests that domain exceptions and DRF ValidationErrors
produce the uniform error format with correct status codes.
"""

import pytest
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.test import APIRequestFactory

from apps.core.exceptions import (
    BusinessRuleViolation,
    DuplicateApplication,
    InvalidTransition,
    OfferNotAvailable,
    OfferRestricted,
    custom_exception_handler,
)


@pytest.fixture
def request_factory():
    """Provide a request factory for testing."""
    return APIRequestFactory()


class TestDomainExceptions:
    """Tests for domain exceptions producing uniform error format."""

    def test_invalid_transition_exception_format(self, request_factory):
        """Test InvalidTransition produces correct error format with 409."""
        request = request_factory.get("/")
        exc = InvalidTransition(detail="Cannot transition from draft to published")

        response = custom_exception_handler(exc, {"request": request})

        assert response is not None
        assert response.status_code == 409
        data = response.data
        assert data == {
            "error": {
                "code": "invalid_transition",
                "message": "Cannot transition from draft to published",
                "details": {},
            }
        }

    def test_duplicate_application_exception_format(self, request_factory):
        """Test DuplicateApplication produces correct error format with 409."""
        request = request_factory.post("/")
        exc = DuplicateApplication(details={"offer_id": "123"})

        response = custom_exception_handler(exc, {"request": request})

        assert response is not None
        assert response.status_code == 409
        data = response.data
        assert data["error"]["code"] == "duplicate_application"
        assert data["error"]["details"]["offer_id"] == "123"

    def test_offer_restricted_exception_format(self, request_factory):
        """Test OfferRestricted produces correct error format with 403."""
        request = request_factory.get("/")
        exc = OfferRestricted()

        response = custom_exception_handler(exc, {"request": request})

        assert response is not None
        assert response.status_code == 403
        data = response.data
        assert data["error"]["code"] == "offer_restricted"

    def test_offer_not_available_exception_format(self, request_factory):
        """Test OfferNotAvailable produces correct error format with 400."""
        request = request_factory.post("/")
        exc = OfferNotAvailable(detail="Offer has expired")

        response = custom_exception_handler(exc, {"request": request})

        assert response is not None
        assert response.status_code == 400
        data = response.data
        assert data["error"]["code"] == "offer_not_available"
        assert data["error"]["message"] == "Offer has expired"

    def test_business_rule_violation_exception_format(self, request_factory):
        """Test BusinessRuleViolation produces correct error format with 422."""
        request = request_factory.post("/")
        exc = BusinessRuleViolation(detail="Student cannot apply to own company offer")

        response = custom_exception_handler(exc, {"request": request})

        assert response is not None
        assert response.status_code == 422
        data = response.data
        assert data["error"]["code"] == "business_rule_violation"


class TestDRFValidationError:
    """Tests for DRF ValidationError producing uniform error format."""

    def test_drf_validation_error_dict_format(self, request_factory):
        """Test DRF ValidationError with dict detail produces correct format."""
        request = request_factory.post("/")
        exc = DRFValidationError({"email": ["Enter a valid email address."]})

        response = custom_exception_handler(exc, {"request": request})

        assert response is not None
        assert response.status_code == 400
        data = response.data
        assert data["error"]["code"] == "validation_error"
        assert "email" in data["error"]["details"]

    def test_drf_validation_error_list_format(self, request_factory):
        """Test DRF ValidationError with list detail produces correct format."""
        request = request_factory.post("/")
        exc = DRFValidationError(["Invalid input."])

        response = custom_exception_handler(exc, {"request": request})

        assert response is not None
        assert response.status_code == 400
        data = response.data
        assert data["error"]["code"] == "validation_error"
        assert "non_field_errors" in data["error"]["details"]


class TestDjangoValidationError:
    """Tests for Django ValidationError producing uniform error format."""

    def test_django_validation_error_message_dict(self, request_factory):
        """Test Django ValidationError with message_dict produces correct format."""
        request = request_factory.post("/")
        exc = DjangoValidationError({"field1": ["Error 1"], "field2": ["Error 2"]})

        response = custom_exception_handler(exc, {"request": request})

        assert response is not None
        assert response.status_code == 400
        data = response.data
        assert data["error"]["code"] == "validation_error"
        assert "field1" in data["error"]["details"]
        assert "field2" in data["error"]["details"]

    def test_django_validation_error_messages(self, request_factory):
        """Test Django ValidationError with messages produces correct format."""
        request = request_factory.post("/")
        exc = DjangoValidationError(["Error 1", "Error 2"])

        response = custom_exception_handler(exc, {"request": request})

        assert response is not None
        assert response.status_code == 400
        data = response.data
        assert data["error"]["code"] == "validation_error"
        assert "messages" in data["error"]["details"]
