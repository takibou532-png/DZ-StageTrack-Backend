"""Matching services for DZ-StageTrack.

Business logic for match score computation. Uses the pure scoring
functions from ``apps.matching.scoring``.
"""
from typing import Optional

from apps.matching.scoring import calculate_match_score


class MatchingService:
    """Service providing match score helpers.

    All database access goes through repositories; the score
    calculation itself is delegated to the pure function in
    ``apps.matching.scoring``.
    """

    @staticmethod
    def get_student_skill_ids(student_profile) -> set:
        """Return the set of skill IDs the student has.

        The student's skills are fetched once (via the repository).
        """
        from apps.students.repositories import StudentSkillRepository

        return {str(skill_id) for skill_id in StudentSkillRepository.get_skill_ids(student_profile)}

    @staticmethod
    def get_match_score(student_skill_ids: set, offer) -> Optional:
        """Calculate the match score for one offer.

        Args:
            student_skill_ids: set of the student's skill IDs (strings).
            offer: an InternshipOffer instance (its offer skills are
                used; they are expected to be prefetched).

        Returns:
            Decimal score (2 places) or None if the offer has no skills.
        """
        offer_skills = []
        for offer_skill in offer.offer_skills.all():
            offer_skills.append((str(offer_skill.skill_id), offer_skill.skill.points))
        return calculate_match_score(student_skill_ids, offer_skills)
