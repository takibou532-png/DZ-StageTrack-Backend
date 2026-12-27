"""Test scenarios for match score calculation"""

from decimal import Decimal, ROUND_HALF_UP
from apps.matching.scoring import calculate_match_score

# Test case 1: Offer with no skills
student_skills = {"skill1", "skill2"}
offer_skills = []
score = calculate_match_score(student_skills, offer_skills)
print(f"Offer with no skills: {score}")  # Should be None

# Test case 2: Student with no skills, offer with skills
student_skills = set()
offer_skills = [("skill1", 10), ("skill2", 20)]
score = calculate_match_score(student_skills, offer_skills)
print(f"Student with no skills, offer with skills: {score}")  # Should be 0.00

# Test case 2: Student with some skills matching offer skills
student_skills = {"skill1"}
offer_skills = [("skill1", 10), ("skill2", 20)]
score = calculate_match_score(student_skills, offer_skills)
print(f"Student has skill1, offer has skills1 and skill2: {score}")  # Should be 50.00 (10/30 * 100)

# Test case 3: Student has all skills
student_skills = {"skill1", "skill2"}
offer_skills = [("skill1", 10), ("skill2", 20)]
score = calculate_match_score(student_skills, offer_skills)
print(f"Student has all skills: {score}")  # Should be 100.00

# Test case 4: Extra student skills (should not affect score)
student_skills = {"skill1", "skill3"}  # skill3 is extra
offer_skills = [("skill1", 10), ("skill2", 20)]
score = calculate_match_score(student_skills, offer_skills)
print(f"Student has extra skill3: {score}")  # Should be 50.00 (10/30 * 100)