"""Offer serializers for DZ-StageTrack."""

from rest_framework import serializers

from apps.offers.models import InternshipOffer


class OfferSkillSerializer(serializers.Serializer):
    """Serializer for offer skill (id, name, points)."""

    id = serializers.UUIDField(source="skill.id")
    name = serializers.CharField(source="skill.name")
    points = serializers.IntegerField(source="skill.points")


class OfferAllowedUniversitySerializer(serializers.Serializer):
    """Serializer for offer allowed university."""

    id = serializers.UUIDField(source="university.id")
    name = serializers.CharField(source="university.name")
    code = serializers.CharField(source="university.code")
    wilaya = serializers.CharField(source="university.wilaya")
    is_partner = serializers.BooleanField(source="university.is_partner")


class CompanyNestedSerializer(serializers.Serializer):
    """Nested company serializer for offer responses."""

    id = serializers.UUIDField()
    name = serializers.CharField()
    wilaya = serializers.CharField()
    logo_url = serializers.URLField(allow_null=True)


class InternshipOfferBaseSerializer(serializers.ModelSerializer):
    """Base serializer for InternshipOffer."""

    skill_ids = serializers.ListField(
        child=serializers.UUIDField(), write_only=True, required=False
    )
    university_ids = serializers.ListField(
        child=serializers.UUIDField(), write_only=True, required=False
    )

    class Meta:
        model = InternshipOffer
        fields = [
            "id",
            "title",
            "description",
            "type",
            "duration_months",
            "wilaya",
            "is_remote",
            "deadline",
            "status",
            "is_restricted",
            "skill_ids",
            "university_ids",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "status", "created_at", "updated_at"]


class InternshipOfferCreateSerializer(InternshipOfferBaseSerializer):
    """Serializer for creating an offer."""

    class Meta(InternshipOfferBaseSerializer.Meta):
        fields = [
            "title",
            "description",
            "type",
            "duration_months",
            "wilaya",
            "is_remote",
            "deadline",
            "is_restricted",
            "skill_ids",
            "university_ids",
        ]


class InternshipOfferUpdateSerializer(InternshipOfferBaseSerializer):
    """Serializer for updating an offer."""

    class Meta(InternshipOfferBaseSerializer.Meta):
        fields = [
            "title",
            "description",
            "type",
            "duration_months",
            "wilaya",
            "is_remote",
            "deadline",
            "is_restricted",
            "skill_ids",
            "university_ids",
        ]


class InternshipOfferListSerializer(serializers.ModelSerializer):
    """Serializer for listing offers (company or student view)."""

    company = CompanyNestedSerializer(read_only=True)
    skills = OfferSkillSerializer(source="offer_skills", many=True, read_only=True)
    allowed_universities = OfferAllowedUniversitySerializer(many=True, read_only=True)

    class Meta:
        model = InternshipOffer
        fields = [
            "id",
            "title",
            "description",
            "type",
            "duration_months",
            "wilaya",
            "is_remote",
            "deadline",
            "status",
            "is_restricted",
            "company",
            "skills",
            "allowed_universities",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class InternshipOfferDetailSerializer(serializers.ModelSerializer):
    """Serializer for offer detail view."""

    company = CompanyNestedSerializer(read_only=True)
    skills = OfferSkillSerializer(source="offer_skills", many=True, read_only=True)
    allowed_universities = OfferAllowedUniversitySerializer(many=True, read_only=True)

    class Meta:
        model = InternshipOffer
        fields = [
            "id",
            "title",
            "description",
            "type",
            "duration_months",
            "wilaya",
            "is_remote",
            "deadline",
            "status",
            "is_restricted",
            "company",
            "skills",
            "allowed_universities",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class InternshipOfferPublishSerializer(serializers.Serializer):
    """Serializer for publish action (empty body)."""

    pass


class InternshipOfferCloseSerializer(serializers.Serializer):
    """Serializer for close action (empty body)."""

    pass


class CompanyOfferListSerializer(serializers.ModelSerializer):
    """Serializer for company's offer list (includes allowed_universities)."""

    skills = OfferSkillSerializer(source="offer_skills", many=True, read_only=True)
    allowed_universities = OfferAllowedUniversitySerializer(many=True, read_only=True)

    class Meta:
        model = InternshipOffer
        fields = [
            "id",
            "title",
            "type",
            "duration_months",
            "wilaya",
            "is_remote",
            "deadline",
            "status",
            "is_restricted",
            "skills",
            "allowed_universities",
            "created_at",
        ]
        read_only_fields = fields


class StudentOfferListSerializer(serializers.ModelSerializer):
    """Serializer for student's offer list (excludes allowed_universities)."""

    company = CompanyNestedSerializer(read_only=True)
    skills = OfferSkillSerializer(source="offer_skills", many=True, read_only=True)
    match_score = serializers.DecimalField(
        max_digits=5, decimal_places=2, read_only=True, allow_null=True
    )

    class Meta:
        model = InternshipOffer
        fields = [
            "id",
            "title",
            "description",
            "type",
            "duration_months",
            "wilaya",
            "is_remote",
            "deadline",
            "status",
            "is_restricted",
            "company",
            "skills",
            "match_score",
            "created_at",
        ]
        read_only_fields = fields