"""Applications services for DZ-StageTrack.

Business logic for applications app.
"""

from typing import Any

from django.db import IntegrityError, transaction
from django.http import Http404
from django.utils import timezone

from apps.accounts.models import UserRole
from apps.applications.models import Application, ApplicationStatus
from apps.applications.repositories import (
    ApplicationRepository,
    ApplicationStatusHistoryRepository,
)
from apps.core.exceptions import (
    DuplicateApplication,
    InvalidTransition,
    OfferNotAvailable,
    OfferRestricted,
)
from apps.integrations.services import GitHubService
from apps.offers.models import InternshipOffer
from apps.offers.repositories import InternshipOfferRepository
from apps.matching.services import MatchingService
from apps.students.models import (
    CVEducation,
    CVExperience,
    CVProject,
    CVLanguage,
    StudentProfile,
    StudentSkill,
)


def get_student_profile(user) -> StudentProfile | None:
    """Get the StudentProfile for a user (or None)."""
    from apps.students.repositories import StudentProfileRepository

    return StudentProfileRepository.get_by_user_id(str(user.id))


def get_company_for_user(user):
    """Get the CompanyProfile for a company user (or None)."""
    from apps.companies.models import CompanyProfile

    try:
        return CompanyProfile.objects.get(user=user)
    except CompanyProfile.DoesNotExist:
        return None


class ApplicationService:
    """Service for Application operations."""

    # ------------------------------------------------------------------
    # Apply rules, in order:
    # 1. unknown or DRAFT offer -> 404
    # 2. CLOSED or past deadline -> 400 OfferNotAvailable
    # 3. already applied -> 409 DuplicateApplication
    # 4. restricted and student's university not allowed (or empty) -> 403
    # ------------------------------------------------------------------

    @staticmethod
    def apply(student_profile: StudentProfile, offer_id: str, cover_letter: str = "") -> Application:
        """Apply to an offer following the ordered rules."""
        offer = InternshipOfferRepository.get_by_id(offer_id)
        if offer is None or offer.status == InternshipOffer.Status.DRAFT:
            raise Http404("Offer not found.")

        today = timezone.localdate()
        if offer.status == InternshipOffer.Status.CLOSED or offer.deadline < today:
            raise OfferNotAvailable()

        student = student_profile.user

        if ApplicationRepository.get_by_student_and_offer(student, offer) is not None:
            raise DuplicateApplication()

        if offer.is_restricted:
            allowed = False
            if student_profile.university_id is not None:
                allowed = offer.allowed_universities.filter(
                    university_id=student_profile.university_id
                ).exists()
            if not allowed:
                raise OfferRestricted()

        with transaction.atomic():
            student_skill_ids = MatchingService.get_student_skill_ids(
                student_profile
            )
            match_score = MatchingService.get_match_score(student_skill_ids, offer)

            try:
                application = ApplicationRepository.create(
                    student=student,
                    offer=offer,
                    status=ApplicationStatus.RECEIVED,
                    match_score=match_score,
                    cover_letter=cover_letter,
                )
            except IntegrityError:
                raise DuplicateApplication()

            # First history row for the new application.
            ApplicationStatusHistoryRepository.create(
                application=application,
                from_status="",
                to_status=ApplicationStatus.RECEIVED,
                changed_by=student,
                note="Application created.",
            )

        # Re-fetch with select_related/prefetch applied.
        return ApplicationRepository.get_by_id(application.id)

    @staticmethod
    def set_status(
        user, application_id: str, new_status: str, note: str = ""
    ) -> Application:
        """Change the status of an application.

        The row is locked (select_for_update) and the history row is
        written in the same transaction.
        """
        if new_status not in ApplicationStatus.values:
            raise InvalidTransition()

        with transaction.atomic():
            application = ApplicationRepository.get_for_update(application_id)
            if application is None:
                raise Http404("Application not found.")

            if not application.can_transition_to(new_status):
                raise InvalidTransition()

            from_status = application.status
            application.status = new_status
            application.save(update_fields=["status"])

            ApplicationStatusHistoryRepository.create(
                application=application,
                from_status=from_status,
                to_status=new_status,
                changed_by=user,
                note=note,
            )

        # Re-fetch so the response includes the new history row.
        return ApplicationRepository.get_by_id(application_id)

    @staticmethod
    def list_for_student(user) -> Any:
        """List the user's applications (paginated by the view)."""
        return ApplicationRepository.get_for_student(user)

    @staticmethod
    def list_for_offer(offer: InternshipOffer):
        """List applications for an offer (score desc, nulls last)."""
        return ApplicationRepository.get_for_offer(offer)

    # ------------------------------------------------------------------
    # Access control
    # ------------------------------------------------------------------

    @staticmethod
    def can_access(user, application: Application) -> bool:
        """Whether the user may see/change this application."""
        if user.role == UserRole.STUDENT:
            return application.student_id == user.id
        if user.role == UserRole.COMPANY:
            company = get_company_for_user(user)
            if company is None:
                return False
            return application.offer.company_id == company.id
        return False

    @staticmethod
    def get_application_for_user(user, application_id: str) -> Application | None:
        """Get an application the user is allowed to access (or None)."""
        application = ApplicationRepository.get_by_id(application_id)
        if application is None:
            return None
        if not ApplicationService.can_access(user, application):
            return None
        return application

    # ------------------------------------------------------------------
    # Candidate data
    # ------------------------------------------------------------------

    @staticmethod
    def get_candidate(application: Application) -> dict:
        """Build the candidate payload (profile, skills, CV)."""
        student = application.student
        profile = get_student_profile(student) or StudentProfile.objects.filter(
            user=student
        ).first()

        skills = []
        if profile is not None:
            skills = [
                {
                    "id": str(skill.skill_id),
                    "name": skill.skill.name,
                    "points": skill.skill.points,
                }
                for skill in StudentSkill.objects.filter(student=profile).select_related(
                    "skill"
                )
            ]

        profile_data = None
        if profile is not None:
            profile_data = {
                "first_name": profile.first_name,
                "last_name": profile.last_name,
                "university": None
                if profile.university is None
                else {
                    "id": str(profile.university.id),
                    "name": profile.university.name,
                    "code": profile.university.code,
                },
            }

        cv = {
            "educations": [
                {
                    "id": str(item.id),
                    "institution": item.institution,
                    "degree": item.degree,
                    "field": item.field,
                    "start_date": item.start_date.isoformat(),
                    "end_date": item.end_date.isoformat() if item.end_date else None,
                }
                for item in CVEducation.objects.filter(student=profile)
            ],
            "experiences": [
                {
                    "id": str(item.id),
                    "title": item.title,
                    "organization": item.organization,
                    "start_date": item.start_date.isoformat(),
                    "end_date": item.end_date.isoformat() if item.end_date else None,
                    "description": item.description,
                }
                for item in CVExperience.objects.filter(student=profile)
            ],
            "projects": [
                {
                    "id": str(item.id),
                    "title": item.title,
                    "description": item.description,
                    "url": item.url,
                }
                for item in CVProject.objects.filter(student=profile)
            ],
            "languages": [
                {
                    "id": str(item.id),
                    "name": item.name,
                    "level": item.level,
                }
                for item in CVLanguage.objects.filter(student=profile)
            ],
        }

        # Cached GitHub data only: this never calls GitHub.
        github = GitHubService.get_candidate_github(profile)

        return {
            "student": {"id": str(student.id), "email": student.email},
            "profile": profile_data,
            "skills": skills,
            "cv": cv,
            "github": github,
        }
