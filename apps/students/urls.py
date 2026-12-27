"""Student URLs for DZ-StageTrack."""

from django.urls import path

from apps.students.views import (
    CVEducationDetailView,
    CVEducationListCreateView,
    CVExperienceDetailView,
    CVExperienceListCreateView,
    CVLanguageDetailView,
    CVLanguageListCreateView,
    CVProjectDetailView,
    CVProjectListCreateView,
    StudentProfileView,
    StudentSkillsView,
)

urlpatterns = [
    # Student Profile
    path("me", StudentProfileView.as_view(), name="student-profile"),
    path("me/skills", StudentSkillsView.as_view(), name="student-skills"),
    # CV - Educations
    path(
        "me/cv/educations",
        CVEducationListCreateView.as_view(),
        name="cv-education-list",
    ),
    path(
        "me/cv/educations/<uuid:education_id>",
        CVEducationDetailView.as_view(),
        name="cv-education-detail",
    ),
    # CV - Experiences
    path(
        "me/cv/experiences",
        CVExperienceListCreateView.as_view(),
        name="cv-experience-list",
    ),
    path(
        "me/cv/experiences/<uuid:experience_id>",
        CVExperienceDetailView.as_view(),
        name="cv-experience-detail",
    ),
    # CV - Projects
    path(
        "me/cv/projects",
        CVProjectListCreateView.as_view(),
        name="cv-project-list",
    ),
    path(
        "me/cv/projects/<uuid:project_id>",
        CVProjectDetailView.as_view(),
        name="cv-project-detail",
    ),
    # CV - Languages
    path(
        "me/cv/languages",
        CVLanguageListCreateView.as_view(),
        name="cv-language-list",
    ),
    path(
        "me/cv/languages/<uuid:language_id>",
        CVLanguageDetailView.as_view(),
        name="cv-language-detail",
    ),
]
