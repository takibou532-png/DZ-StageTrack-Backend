"""Accounts URLs for DZ-StageTrack.

URL routing for accounts app.
"""

from django.urls import path

from apps.accounts.views import (
    LoginView,
    LogoutView,
    MeView,
    RefreshView,
    RegisterCompanyView,
    RegisterStudentView,
)

urlpatterns = [
    path("register/student", RegisterStudentView.as_view(), name="register-student"),
    path("register/company", RegisterCompanyView.as_view(), name="register-company"),
    path("login", LoginView.as_view(), name="login"),
    path("refresh", RefreshView.as_view(), name="refresh"),
    path("logout", LogoutView.as_view(), name="logout"),
    path("me", MeView.as_view(), name="me"),
]
