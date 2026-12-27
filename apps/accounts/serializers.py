"""Accounts serializers for DZ-StageTrack.

Serialization for accounts app - validation of shape only, no business logic.
"""

from rest_framework import serializers

from apps.accounts.models import User


class RegisterSerializer(serializers.Serializer):
    """Serializer for user registration.

    Validates email, password, and password confirmation.
    """

    email = serializers.EmailField(required=True)
    password = serializers.CharField(required=True, write_only=True, min_length=8)
    password_confirm = serializers.CharField(required=True, write_only=True)

    def validate(self, attrs):
        """Validate that passwords match."""
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError(
                {"password_confirm": "Passwords do not match."}
            )
        return attrs


class LoginSerializer(serializers.Serializer):
    """Serializer for user login.

    Validates email and password.
    """

    email = serializers.EmailField(required=True)
    password = serializers.CharField(required=True, write_only=True)


class RefreshSerializer(serializers.Serializer):
    """Serializer for token refresh.

    Validates refresh token.
    """

    refresh = serializers.CharField(required=True, write_only=True)


class LogoutSerializer(serializers.Serializer):
    """Serializer for user logout.

    Validates refresh token to blacklist.
    """

    refresh = serializers.CharField(required=True, write_only=True)


class UserSerializer(serializers.ModelSerializer):
    """Serializer for user representation.

    Read-only fields for user profile data.
    """

    class Meta:
        model = User
        fields = ("id", "email", "role", "created_at")
        read_only_fields = fields


class AuthResponseSerializer(serializers.Serializer):
    """Serializer for auth response documentation.

    Used for OpenAPI schema generation.
    """

    access = serializers.CharField()
    refresh = serializers.CharField()
    user = UserSerializer()
