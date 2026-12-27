"""
Root URL configuration for DZ-StageTrack.

Routes:
- /admin/ -> Django admin
- /api/v1/ -> API v1 (includes core, accounts, catalog, etc.)
- /schema -> OpenAPI schema (drf-spectacular)
- /docs -> Swagger UI (drf-spectacular)
"""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    # Django admin
    path("admin/", admin.site.urls),
    # API v1
    path("api/v1/", include("apps.core.urls")),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/", include("apps.catalog.urls")),
    path("api/v1/students/", include("apps.students.urls")),
    path("api/v1/students/", include("apps.integrations.urls")),
    path("api/v1/companies/", include("apps.companies.urls")),
    path("api/v1/", include("apps.offers.urls")),
    path("api/v1/", include("apps.applications.urls")),
    # path("api/v1/matching/", include("apps.matching.urls")),
    # path("api/v1/integrations/", include("apps.integrations.urls")),
    # OpenAPI schema and Swagger UI
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
]
