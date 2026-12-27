"""
Matching scoring functions for DZ-StageTrack.

Pure functions for calculating match scores between students and offers.
No database access - pure business logic.
"""
from decimal import Decimal, ROUND_HALF_UP
from typing import Set, List, Tuple, Optional


def calculate_match_score(student_skill_ids: Set[str], offer_skills: List[Tuple[str, int]]) -> Optional[Decimal]:
    """
    Calculate match score between a student and an offer.

    Args:
        student_skill_ids: Set of student's skill IDs
        offer_skills: List of (skill_id, points) tuples for the offer

    Returns:
        Decimal with 2 decimal places (rounded half up), or None if offer has no skills
    """
    # If offer has no skills, return None
    if not offer_skills:
        return None

    # Calculate total points of all offer skills
    total_points = sum(points for _, points in offer_skills)

    # Calculate sum of points of offer skills that student has
    student_points = 0
    for skill_id, points in offer_skills:
        if skill_id in student_skill_ids:
            student_points += points

    # Calculate percentage
    if total_points == 0:
        return Decimal('0.00')

    score = (student_points / total_points) * 100

    # Round to 2 decimal places using ROUND_HALF_UP
    return Decimal(str(score)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def rank_offers_for_student(
    student_profile: dict,
    offers: List[dict]
) -> List[Tuple[dict, Decimal]]:
    """
    Rank offers for a student by match score.

    Args:
        student_profile: Student profile data
        offers: List of offer data

    Returns:
        List of (offer, score) tuples sorted by score descending
    """
    # Extract student's skill IDs from profile
    student_skill_ids = set()
    if 'skills' in student_profile and isinstance(student_profile['skills'], list):
        student_skill_ids = {skill['skill_id'] for skill in student_profile['skills']}

    # Calculate scores for each offer
    offer_scores = []
    for offer in offers:
        # Extract offer's skills as (skill_id, points) tuples
        offer_skills = []
        if 'skills' in offer and isinstance(offer['skills'], list):
            for skill_data in offer['skills']:
                # Assuming skill_data has 'skill_id' and 'points' fields
                skill_id = str(skill_data['skill_id'])
                points = skill_data['points']
                offer_skills.append((skill_id, points))

        # Calculate match score
        score = calculate_match_score(student_skill_ids, offer_skills)
        offer_scores.append((offer, score))

    # Sort by score descending, treating None scores as lowest
    offer_scores.sort(key=lambda x: (x[1] is None, -float(x[1]) if x[1] is not None else 0))

    return offer_scores