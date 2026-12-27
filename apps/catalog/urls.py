"""Catalog URLs for DZ-StageTrack.

URL routing for catalog app.
"""

from django.urls import path

from apps.catalog.views import (
    CatalogImportView,
    SkillCreateView,
    SkillDetailView,
    SkillListView,
    SpecialtyListView,
    UniversityListView,
)

urlpatterns = [
    path("universities", UniversityListView.as_view(), name="university-list"),
    path("specialties", SpecialtyListView.as_view(), name="specialty-list"),
    path("skills", SkillListView.as_view(), name="skill-list"),
    path("skills", SkillCreateView.as_view(), name="skill-create"),
    path("skills/<uuid:skill_id>", SkillDetailView.as_view(), name="skill-detail"),
    path("catalog/import", CatalogImportView.as_view(), name="catalog-import"),
]
