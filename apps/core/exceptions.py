"""
Core exceptions for DZ-StageTrack.

Provides domain-specific exceptions and a unified exception handler
that returns a consistent error format for all error types.
"""

import logging
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import ProtectedError
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)


class DomainError(Exception):
    """
    Base class for domain-specific errors.

    All domain errors should inherit from this class and define
    status_code, default_code, and default_detail.
    """

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_code: str = "internal_error"
    default_detail: str = "An internal error occurred."

    def __init__(
        self,
        detail: str | None = None,
        code: str | None = None,
        details: dict[str, Any] | None = None,
    ):
        self.detail = detail or self.default_detail
        self.code = code or self.default_code
        self.details = details or {}
        super().__init__(self.detail)


class InvalidTransition(DomainError):
    """Raised when an invalid state transition is attempted."""

    status_code = status.HTTP_409_CONFLICT
    default_code = "invalid_transition"
    default_detail = "Invalid state transition."


class InvalidReference(DomainError):
    """Raised when a referenced resource is not found or invalid."""

    status_code = status.HTTP_409_CONFLICT
    default_code = "invalid_reference"
    default_detail = "Referenced resource not found."


class ValidationError(DomainError):
    """Raised when validation fails."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "validation_error"
    default_detail = "Validation failed."


class DuplicateApplication(DomainError):
    """Raised when a duplicate application is detected."""

    status_code = status.HTTP_409_CONFLICT
    default_code = "duplicate_application"
    default_detail = "An application for this offer already exists."


class OfferRestricted(DomainError):
    """Raised when access to an offer is restricted."""

    status_code = status.HTTP_403_FORBIDDEN
    default_code = "offer_restricted"
    default_detail = "This offer is restricted and cannot be accessed."


class OfferNotAvailable(DomainError):
    """Raised when an offer is not available for application."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "offer_not_available"
    default_detail = "This offer is not available for applications."


class BusinessRuleViolation(DomainError):
    """Raised when a business rule is violated."""

    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    default_code = "business_rule_violation"
    default_detail = "Business rule violation."


class ExternalServiceError(DomainError):
    """Raised when an external service call fails."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_code = "external_service_error"
    default_detail = "External service temporarily unavailable."


class EmailAlreadyUsed(DomainError):
    """Raised when attempting to register with an already used email."""

    status_code = status.HTTP_409_CONFLICT
    default_code = "email_already_used"
    default_detail = "An account with this email already exists."


class InvalidCredentials(DomainError):
    """Raised when authentication credentials are invalid.

    Uses a generic message to prevent user enumeration.
    """

    status_code = status.HTTP_401_UNAUTHORIZED
    default_code = "invalid_credentials"
    default_detail = "Invalid email or password."


class AccountDisabled(DomainError):
    """Raised when attempting to authenticate with a disabled account."""

    status_code = status.HTTP_403_FORBIDDEN
    default_code = "account_disabled"
    default_detail = "This account has been disabled."


class DuplicateEntry(DomainError):
    """Raised when attempting to create a duplicate entry."""

    status_code = status.HTTP_409_CONFLICT
    default_code = "duplicate_entry"
    default_detail = "An entry with this identifier already exists."


def _build_error_response(
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
) -> Response:
    """
    Build a standardized error response.

    Args:
        code: Error code (snake_case)
        message: Human-readable error message
        details: Optional additional details
        status_code: HTTP status code

    Returns:
        Response with standardized error format
    """
    error_data = {
        "error": {
            "code": code,
            "message": message,
            "details": details or {},
        }
    }
    return Response(error_data, status=status_code)


def custom_exception_handler(
    exc: Exception, context: dict[str, Any]
) -> Response | None:
    """
    Custom exception handler for DRF.

    Wraps DRF's default handler and ensures all errors return
    a uniform format:
    {
        "error": {
            "code": "error_code",
            "message": "Human readable message",
            "details": {}
        }
    }

    Args:
        exc: The exception that was raised
        context: The context in which the exception occurred

    Returns:
        Response with standardized error format, or None if unhandled
    """
    # First, let DRF handle the exception
    response = drf_exception_handler(exc, context)

    # Handle DomainError subclasses
    if isinstance(exc, DomainError):
        logger.warning(
            "Domain error: %s - %s",
            exc.code,
            exc.detail,
            extra={"details": exc.details},
        )
        return _build_error_response(
            code=exc.code,
            message=exc.detail,
            details=exc.details,
            status_code=exc.status_code,
        )

    # Handle Django ValidationError
    if isinstance(exc, DjangoValidationError):
        logger.warning("Django validation error: %s", exc)
        details = {}
        if hasattr(exc, "message_dict"):
            details = exc.message_dict
        elif hasattr(exc, "messages"):
            details = {"messages": exc.messages}
        return _build_error_response(
            code="validation_error",
            message="Validation failed.",
            details=details,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    # Handle DRF ValidationError
    if isinstance(exc, DRFValidationError):
        logger.warning("DRF validation error: %s", exc.detail)
        details = (
            exc.detail
            if isinstance(exc.detail, dict)
            else {"non_field_errors": exc.detail}
        )
        return _build_error_response(
            code="validation_error",
            message="Validation failed.",
            details=details,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    # Handle Http404
    if isinstance(exc, Http404):
        logger.info("Not found: %s", exc)
        return _build_error_response(
            code="not_found",
            message="The requested resource was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    # Handle ProtectedError (on_delete=PROTECT violations)
    if isinstance(exc, ProtectedError):
        logger.warning("Protected error: %s", exc)
        protected_objects = list(exc.protected_objects)
        details = {
            "protected_objects": [
                f"{obj._meta.verbose_name}: {obj}" for obj in protected_objects
            ]
        }
        return _build_error_response(
            code="resource_in_use",
            message=(
                "Cannot delete this resource because it is "
                "referenced by other records."
            ),
            details=details,
            status_code=status.HTTP_409_CONFLICT,
        )

    # If DRF handled it, reformat the response
    if response is not None:
        # Extract error code and message from DRF response
        error_code = "error"
        error_message = "An error occurred."
        details = {}

        if isinstance(response.data, dict):
            if "detail" in response.data:
                error_message = str(response.data["detail"])
                # Try to get code from detail if it's an ErrorDetail
                if hasattr(response.data["detail"], "code"):
                    error_code = response.data["detail"].code
            elif "non_field_errors" in response.data:
                error_message = str(response.data["non_field_errors"][0])
            else:
                # Use first field error
                for field, errors in response.data.items():
                    if isinstance(errors, list) and errors:
                        error_message = str(errors[0])
                        if hasattr(errors[0], "code"):
                            error_code = errors[0].code
                        details = {field: errors}
                        break

        # Map status code to error code, overriding DRF's default codes for consistency
        status_code_map = {
            400: "bad_request",
            401: "unauthorized",
            403: "forbidden",
            404: "not_found",
            405: "method_not_allowed",
            409: "conflict",
            422: "unprocessable_entity",
            429: "rate_limited",
            500: "internal_error",
            503: "service_unavailable",
        }
        error_code = status_code_map.get(response.status_code, error_code)

        return _build_error_response(
            code=error_code,
            message=error_message,
            details=details,
            status_code=response.status_code,
        )

    # Unhandled exception - log and return 500
    logger.exception("Unhandled exception: %s", exc)
    return _build_error_response(
        code="internal_error",
        message="An internal server error occurred.",
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
