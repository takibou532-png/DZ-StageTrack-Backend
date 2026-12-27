"""Student serializers for DZ-StageTrack.

Serialization for students app.
"""

from rest_framework import serializers

from apps.catalog.serializers import (
    SkillSerializer,
    SpecialtySerializer,
    UniversitySerializer,
)
from apps.students.models import (
    CVEducation,
    CVExperience,
    CVLanguage,
    CVProject,
    StudentProfile,
    StudentSkill,
)


class StudentProfileSerializer(serializers.ModelSerializer):
    """Serializer for StudentProfile model."""

    university = UniversitySerializer(read_only=True)
    specialty = SpecialtySerializer(read_only=True)
    skills = SkillSerializer(source="student_skills.skill", many=True, read_only=True)
    university_id = serializers.UUIDField(
        write_only=True, required=False, allow_null=True
    )
    specialty_id = serializers.UUIDField(
        write_only=True, required=False, allow_null=True
    )

    class Meta:
        model = StudentProfile
        fields = (
            "id",
            "first_name",
            "last_name",
            "university",
            "specialty",
            "university_id",
            "specialty_id",
            "level",
            "graduation_year",
            "phone",
            "bio",
            "github_username",
            "github_synced_at",
            "skills",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "github_username",
            "github_synced_at",
            "skills",
            "created_at",
            "updated_at",
        )


class StudentProfileUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating StudentProfile."""

    university_id = serializers.UUIDField(required=False, allow_null=True)
    specialty_id = serializers.UUIDField(required=False, allow_null=True)

    class Meta:
        model = StudentProfile
        fields = (
            "first_name",
            "last_name",
            "university_id",
            "specialty_id",
            "level",
            "graduation_year",
            "phone",
            "bio",
        )
        extra_kwargs = {
            "first_name": {"required": False},
            "last_name": {"required": False},
            "level": {"required": False},
            "graduation_year": {"required": False},
            "phone": {"required": False},
            "bio": {"required": False},
        }


class StudentSkillSerializer(serializers.ModelSerializer):
    """Serializer for StudentSkill (nested skill)."""

    skill = SkillSerializer(read_only=True)
    skill_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = StudentSkill
        fields = ("skill", "skill_id")
        read_only_fields = ("skill",)


class StudentSkillListSerializer(serializers.Serializer):
    """Serializer for PUT /students/me/skills."""

    skill_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=True,
    )


class CVEducationSerializer(serializers.ModelSerializer):
    """Serializer for CVEducation model."""

    class Meta:
        model = CVEducation
        fields = (
            "id",
            "institution",
            "degree",
            "field",
            "start_date",
            "end_date",
            "description",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class CVEducationCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating CVEducation."""

    class Meta:
        model = CVEducation
        fields = (
            "institution",
            "degree",
            "field",
            "start_date",
            "end_date",
            "description",
        )


class CVEducationUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating CVEducation."""

    class Meta:
        model = CVEducation
        fields = (
            "institution",
            "degree",
            "field",
            "start_date",
            "end_date",
            "description",
        )
        extra_kwargs = {
            "institution": {"required": False},
            "degree": {"required": False},
            "field": {"required": False},
            "start_date": {"required": False},
            "end_date": {"required": False},
            "description": {"required": False},
        }


class CVExperienceSerializer(serializers.ModelSerializer):
    """Serializer for CVExperience model."""

    class Meta:
        model = CVExperience
        fields = (
            "id",
            "title",
            "organization",
            "start_date",
            "end_date",
            "description",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class CVExperienceCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating CVExperience."""

    class Meta:
        model = CVExperience
        fields = (
            "title",
            "organization",
            "start_date",
            "end_date",
            "description",
        )


class CVExperienceUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating CVExperience."""

    class Meta:
        model = CVExperience
        fields = (
            "title",
            "organization",
            "start_date",
            "end_date",
            "description",
        )
        extra_kwargs = {
            "title": {"required": False},
            "organization": {"required": False},
            "start_date": {"required": False},
            "end_date": {"required": False},
            "description": {"required": False},
        }


class CVProjectSerializer(serializers.ModelSerializer):
    """Serializer for CVProject model."""

    class Meta:
        model = CVProject
        fields = (
            "id",
            "title",
            "description",
            "url",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class CVProjectCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating CVProject."""

    class Meta:
        model = CVProject
        fields = ("title", "description", "url")


class CVProjectUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating CVProject."""

    class Meta:
        model = CVProject
        fields = ("title", "description", "url")
        extra_kwargs = {
            "title": {"required": False},
            "description": {"required": False},
            "url": {"required": False},
        }


class CVLanguageSerializer(serializers.ModelSerializer):
    """Serializer for CVLanguage model."""

    class Meta:
        model = CVLanguage
        fields = (
            "id",
            "name",
            "level",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class CVLanguageCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating CVLanguage."""

    class Meta:
        model = CVLanguage
        fields = ("name", "level")


class CVLanguageUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating CVLanguage."""

    class Meta:
        model = CVLanguage
        fields = ("name", "level")
        extra_kwargs = {
            "name": {"required": False},
            "level": {"required": False},
        }
