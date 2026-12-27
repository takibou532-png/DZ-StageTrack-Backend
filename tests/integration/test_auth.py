"""
Integration tests for auth endpoints.

Tests full auth flow, error cases, and edge cases.
"""

import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole


@pytest.mark.django_db
class TestAuthEndpoints:
    """Integration tests for auth endpoints."""

    @pytest.fixture
    def api_client(self):
        """Provide an API client."""
        return APIClient()

    @pytest.fixture
    def student_data(self):
        """Valid student registration data."""
        return {
            "email": "student@example.com",
            "password": "securepass123",
            "password_confirm": "securepass123",
        }

    @pytest.fixture
    def company_data(self):
        """Valid company registration data."""
        return {
            "email": "company@example.com",
            "password": "securepass123",
            "password_confirm": "securepass123",
        }

    def test_register_student_success(self, api_client, student_data):
        """Test successful student registration."""
        url = reverse("register-student")
        response = api_client.post(url, student_data, format="json")

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert "access" in data
        assert "refresh" in data
        assert "user" in data
        assert data["user"]["email"] == "student@example.com"
        assert data["user"]["role"] == "student"
        assert data["user"]["id"] is not None

    def test_register_company_success(self, api_client, company_data):
        """Test successful company registration."""
        url = reverse("register-company")
        response = api_client.post(url, company_data, format="json")

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert "access" in data
        assert "refresh" in data
        assert "user" in data
        assert data["user"]["email"] == "company@example.com"
        assert data["user"]["role"] == "company"

    def test_register_duplicate_email_returns_409(self, api_client, student_data):
        """Test that duplicate email returns 409."""
        url = reverse("register-student")
        # First registration
        api_client.post(url, student_data, format="json")
        # Second registration with same email (different case)
        duplicate_data = student_data.copy()
        duplicate_data["email"] = "STUDENT@EXAMPLE.COM"
        response = api_client.post(url, duplicate_data, format="json")

        assert response.status_code == status.HTTP_409_CONFLICT
        data = response.json()
        assert data["error"]["code"] == "email_already_used"

    def test_register_password_mismatch_returns_400(self, api_client):
        """Test that password mismatch returns 400."""
        url = reverse("register-student")
        data = {
            "email": "test@example.com",
            "password": "securepass123",
            "password_confirm": "differentpass",
        }
        response = api_client.post(url, data, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        data = response.json()
        assert data["error"]["code"] == "validation_error"
        assert "password_confirm" in data["error"]["details"]

    def test_register_weak_password_returns_400(self, api_client):
        """Test that weak password returns 400."""
        url = reverse("register-student")
        data = {
            "email": "test@example.com",
            "password": "123",  # Too short
            "password_confirm": "123",
        }
        response = api_client.post(url, data, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        data = response.json()
        assert data["error"]["code"] == "validation_error"

    def test_login_success(self, api_client, student_data):
        """Test successful login."""
        # First register
        register_url = reverse("register-student")
        api_client.post(register_url, student_data, format="json")

        # Then login
        login_url = reverse("login")
        login_data = {
            "email": student_data["email"],
            "password": student_data["password"],
        }
        response = api_client.post(login_url, login_data, format="json")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "access" in data
        assert "refresh" in data
        assert data["user"]["email"] == student_data["email"]

    def test_login_wrong_password_returns_401(self, api_client, student_data):
        """Test that wrong password returns 401 with generic message."""
        # Register first
        register_url = reverse("register-student")
        api_client.post(register_url, student_data, format="json")

        # Try login with wrong password
        login_url = reverse("login")
        login_data = {"email": student_data["email"], "password": "wrongpassword"}
        response = api_client.post(login_url, login_data, format="json")

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        data = response.json()
        assert data["error"]["code"] == "invalid_credentials"
        assert data["error"]["message"] == "Invalid email or password."

    def test_login_unknown_email_returns_401_same_message(self, api_client):
        """Test that unknown email returns same 401 message (no user enumeration)."""
        login_url = reverse("login")
        login_data = {"email": "unknown@example.com", "password": "anypassword"}
        response = api_client.post(login_url, login_data, format="json")

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        data = response.json()
        assert data["error"]["code"] == "invalid_credentials"
        assert data["error"]["message"] == "Invalid email or password."

    def test_login_inactive_user_returns_403(self, api_client, student_data):
        """Test that inactive user returns 403."""
        # Register first
        register_url = reverse("register-student")
        api_client.post(register_url, student_data, format="json")

        # Deactivate user
        user = User.objects.get(email=student_data["email"])
        user.is_active = False
        user.save()

        # Try login
        login_url = reverse("login")
        login_data = {
            "email": student_data["email"],
            "password": student_data["password"],
        }
        response = api_client.post(login_url, login_data, format="json")

        assert response.status_code == status.HTTP_403_FORBIDDEN
        data = response.json()
        assert data["error"]["code"] == "account_disabled"

    def test_full_flow_register_login_me_refresh_logout(self, api_client, student_data):
        """Test full auth flow: register -> login -> me -> refresh -> logout."""
        # 1. Register
        register_url = reverse("register-student")
        reg_response = api_client.post(register_url, student_data, format="json")
        assert reg_response.status_code == status.HTTP_201_CREATED
        access_token = reg_response.json()["access"]
        refresh_token = reg_response.json()["refresh"]

        # 2. Access /me with access token
        me_url = reverse("me")
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        me_response = api_client.get(me_url)
        assert me_response.status_code == status.HTTP_200_OK
        assert me_response.json()["email"] == student_data["email"]

        # 3. Refresh token
        refresh_url = reverse("refresh")
        refresh_response = api_client.post(
            refresh_url, {"refresh": refresh_token}, format="json"
        )
        assert refresh_response.status_code == status.HTTP_200_OK
        new_access = refresh_response.json()["access"]
        new_refresh = refresh_response.json()["refresh"]
        assert new_access != access_token  # Should be different due to rotation

        # 4. Use new access token
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {new_access}")
        me_response2 = api_client.get(me_url)
        assert me_response2.status_code == status.HTTP_200_OK

        # 5. Logout with new refresh token
        logout_url = reverse("logout")
        logout_response = api_client.post(
            logout_url, {"refresh": new_refresh}, format="json"
        )
        assert logout_response.status_code == status.HTTP_204_NO_CONTENT

        # 6. Old refresh token should be rejected (already blacklisted after refresh)
        logout_response2 = api_client.post(
            logout_url, {"refresh": refresh_token}, format="json"
        )
        assert logout_response2.status_code == status.HTTP_401_UNAUTHORIZED
        data = logout_response2.json()
        assert data["error"]["code"] == "invalid_credentials"

    def test_me_without_token_returns_401(self, api_client):
        """Test that /me without token returns 401 in uniform format."""
        me_url = reverse("me")
        response = api_client.get(me_url)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        data = response.json()
        assert data["error"]["code"] == "unauthorized"
        # Message can be in English or French depending on LANGUAGE_CODE
        assert (
            "authentication" in data["error"]["message"].lower()
            or "authentification" in data["error"]["message"].lower()
        )

    def test_register_admin_role_impossible(self, api_client):
        """Test that registering with ADMIN role is not possible via API."""
        # There's no register/admin endpoint, only student and company
        # Try to inject role in student registration
        url = reverse("register-student")
        data = {
            "email": "admin@example.com",
            "password": "securepass123",
            "password_confirm": "securepass123",
        }
        response = api_client.post(url, data, format="json")

        assert response.status_code == status.HTTP_201_CREATED
        user = User.objects.get(email="admin@example.com")
        assert user.role == UserRole.STUDENT  # Should be student, not admin

    def test_refresh_invalid_token_returns_401(self, api_client):
        """Test that invalid refresh token returns 401."""
        refresh_url = reverse("refresh")
        response = api_client.post(
            refresh_url, {"refresh": "invalid.token.here"}, format="json"
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        data = response.json()
        assert data["error"]["code"] == "invalid_credentials"

    def test_refresh_twice_in_a_row(self, api_client, student_data):
        """Test that a token returned by /auth/refresh can itself be refreshed."""
        register_url = reverse("register-student")
        reg_response = api_client.post(register_url, student_data, format="json")
        assert reg_response.status_code == status.HTTP_201_CREATED
        refresh_token = reg_response.json()["refresh"]

        refresh_url = reverse("refresh")

        # First refresh: old token is blacklisted, new refresh returned
        first = api_client.post(refresh_url, {"refresh": refresh_token}, format="json")
        assert first.status_code == status.HTTP_200_OK
        new_refresh = first.json()["refresh"]
        assert new_refresh != refresh_token

        # Second refresh with the returned token must succeed
        second = api_client.post(refresh_url, {"refresh": new_refresh}, format="json")
        assert second.status_code == status.HTTP_200_OK
        assert "access" in second.json()
        assert "refresh" in second.json()
        assert second.json()["refresh"] != new_refresh

        # The first (now blacklisted) token must be rejected
        third = api_client.post(refresh_url, {"refresh": refresh_token}, format="json")
        assert third.status_code == status.HTTP_401_UNAUTHORIZED
        data = third.json()
        assert data["error"]["code"] == "invalid_credentials"

    def test_logout_requires_auth(self, api_client):
        """Test that logout requires authentication."""
        logout_url = reverse("logout")
        response = api_client.post(logout_url, {"refresh": "some.token"}, format="json")

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        data = response.json()
        assert data["error"]["code"] == "unauthorized"
