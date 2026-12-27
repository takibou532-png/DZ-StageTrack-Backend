"""Accounts views for DZ-StageTrack.

Views for authentication endpoints.
"""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.accounts.serializers import (
    AuthResponseSerializer,
    LoginSerializer,
    LogoutSerializer,
    RefreshSerializer,
    RegisterSerializer,
    UserSerializer,
)
from apps.accounts.services import AuthService
from apps.core.exceptions import (
    AccountDisabled,
    EmailAlreadyUsed,
    InvalidCredentials,
)


class AuthThrottle(UserRateThrottle):
    """Throttle for auth endpoints - stricter rate limiting.

    Uses the 'auth' scope from DEFAULT_THROTTLE_RATES setting.
    """

    scope = "auth"


class RegisterStudentView(APIView):
    """Register a new student account.

    POST /api/v1/auth/register/student
    """

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthThrottle]

    @extend_schema(
        summary="Register student",
        description="Create a new student account and return tokens.",
        request=RegisterSerializer,
        responses={
            201: AuthResponseSerializer,
            400: {"description": "Validation error"},
            409: {"description": "Email already used"},
            429: {"description": "Rate limited"},
        },
        tags=["Auth"],
    )
    def post(self, request):
        """Register a new student."""
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            user = AuthService.register(
                email=serializer.validated_data["email"],
                password=serializer.validated_data["password"],
                role="student",
            )
        except EmailAlreadyUsed as e:
            raise e
        except Exception as e:
            # Re-raise validation errors from Django's password validators
            raise e

        tokens = AuthService.issue_tokens(user)
        response_data = {
            "access": tokens["access"],
            "refresh": tokens["refresh"],
            "user": UserSerializer(user).data,
        }
        return Response(response_data, status=status.HTTP_201_CREATED)


class RegisterCompanyView(APIView):
    """Register a new company account.

    POST /api/v1/auth/register/company
    """

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthThrottle]

    @extend_schema(
        summary="Register company",
        description="Create a new company account and return tokens.",
        request=RegisterSerializer,
        responses={
            201: AuthResponseSerializer,
            400: {"description": "Validation error"},
            409: {"description": "Email already used"},
            429: {"description": "Rate limited"},
        },
        tags=["Auth"],
    )
    def post(self, request):
        """Register a new company."""
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            user = AuthService.register(
                email=serializer.validated_data["email"],
                password=serializer.validated_data["password"],
                role="company",
            )
        except EmailAlreadyUsed as e:
            raise e
        except Exception as e:
            raise e

        tokens = AuthService.issue_tokens(user)
        response_data = {
            "access": tokens["access"],
            "refresh": tokens["refresh"],
            "user": UserSerializer(user).data,
        }
        return Response(response_data, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    """User login endpoint.

    POST /api/v1/auth/login
    """

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthThrottle]

    @extend_schema(
        summary="Login",
        description="Authenticate user and return tokens.",
        request=LoginSerializer,
        responses={
            200: AuthResponseSerializer,
            400: {"description": "Validation error"},
            401: {"description": "Invalid credentials"},
            403: {"description": "Account disabled"},
            429: {"description": "Rate limited"},
        },
        tags=["Auth"],
    )
    def post(self, request):
        """Authenticate user and return tokens."""
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            user = AuthService.authenticate(
                email=serializer.validated_data["email"],
                password=serializer.validated_data["password"],
            )
        except (InvalidCredentials, AccountDisabled) as e:
            raise e

        tokens = AuthService.issue_tokens(user)
        response_data = {
            "access": tokens["access"],
            "refresh": tokens["refresh"],
            "user": UserSerializer(user).data,
        }
        return Response(response_data, status=status.HTTP_200_OK)


class RefreshView(APIView):
    """Token refresh endpoint.

    POST /api/v1/auth/refresh
    """

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthThrottle]

    @extend_schema(
        summary="Refresh token",
        description=(
            "Get a new access token (and refresh token if rotation is enabled)."
        ),
        request=RefreshSerializer,
        responses={
            200: {
                "type": "object",
                "properties": {
                    "access": {"type": "string"},
                    "refresh": {"type": "string"},
                },
            },
            400: {"description": "Invalid or expired refresh token"},
            401: {"description": "Invalid credentials"},
            429: {"description": "Rate limited"},
        },
        tags=["Auth"],
    )
    def post(self, request):
        """Refresh access token using simplejwt's refresh serializer.

        With ROTATE_REFRESH_TOKENS enabled, the old refresh token is
        blacklisted and a new refresh token is returned.
        """
        from rest_framework_simplejwt.exceptions import TokenError
        from rest_framework_simplejwt.serializers import TokenRefreshSerializer
        from rest_framework_simplejwt.tokens import RefreshToken

        from apps.accounts.repositories import UserRepository

        try:
            serializer = TokenRefreshSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
        except TokenError:
            raise InvalidCredentials(detail="Invalid or expired refresh token.")

        refresh_token = serializer.validated_data["refresh"]

        try:
            refresh = RefreshToken(refresh_token)
            user_id = refresh.payload.get("user_id")
            if not user_id:
                raise InvalidCredentials(detail="Invalid refresh token.")

            user = UserRepository.get_by_id(user_id)
            if user is None or not user.is_active:
                raise InvalidCredentials(detail="Invalid or expired refresh token.")

            new_access_token = refresh.access_token
            # Add custom claims to the new access token
            new_access_token["role"] = user.role
            new_access_token["email"] = user.email

            response_data = {
                "access": str(new_access_token),
                "refresh": refresh_token,
            }
            return Response(response_data, status=status.HTTP_200_OK)

        except InvalidCredentials:
            raise
        except Exception as e:
            raise InvalidCredentials(detail="Invalid or expired refresh token.") from e


class LogoutView(APIView):
    """User logout endpoint.

    POST /api/v1/auth/logout
    """

    permission_classes = [IsAuthenticated]
    throttle_classes = [AuthThrottle]

    @extend_schema(
        summary="Logout",
        description="Blacklist the refresh token.",
        request=LogoutSerializer,
        responses={
            204: {"description": "Successfully logged out"},
            400: {"description": "Invalid or expired refresh token"},
            401: {"description": "Authentication required"},
            429: {"description": "Rate limited"},
        },
        tags=["Auth"],
    )
    def post(self, request):
        """Blacklist refresh token."""
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            AuthService.logout(serializer.validated_data["refresh"])
        except InvalidCredentials as e:
            raise e

        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    """Get current user info.

    GET /api/v1/auth/me
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Get current user",
        description="Return the authenticated user's profile.",
        responses={
            200: UserSerializer,
            401: {"description": "Authentication required"},
        },
        tags=["Auth"],
    )
    def get(self, request):
        """Return current user profile."""
        serializer = UserSerializer(request.user)
        return Response(serializer.data, status=status.HTTP_200_OK)
