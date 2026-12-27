"""Catalog serializers for DZ-StageTrack.

Serialization for catalog app.
"""

from rest_framework import serializers

from apps.catalog.models import Skill, Specialty, University, normalize_skill_name


class UniversitySerializer(serializers.ModelSerializer):
    """Serializer for University model."""

    class Meta:
        model = University
        fields = (
            "id",
            "name",
            "code",
            "wilaya",
            "is_partner",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class UniversityCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating University."""

    class Meta:
        model = University
        fields = ("name", "code", "wilaya", "is_partner")


class UniversityUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating University."""

    class Meta:
        model = University
        fields = ("name", "code", "wilaya", "is_partner")
        extra_kwargs = {
            "name": {"required": False},
            "code": {"required": False},
            "wilaya": {"required": False},
            "is_partner": {"required": False},
        }


class SpecialtySerializer(serializers.ModelSerializer):
    """Serializer for Specialty model."""

    class Meta:
        model = Specialty
        fields = ("id", "name", "code", "domain", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")


class SpecialtyCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating Specialty."""

    class Meta:
        model = Specialty
        fields = ("name", "code", "domain")


class SpecialtyUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating Specialty."""

    class Meta:
        model = Specialty
        fields = ("name", "code", "domain")
        extra_kwargs = {
            "name": {"required": False},
            "code": {"required": False},
            "domain": {"required": False},
        }


class SkillSerializer(serializers.ModelSerializer):
    """Serializer for Skill model."""

    class Meta:
        model = Skill
        fields = (
            "id",
            "name",
            "slug",
            "category",
            "points",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "slug", "created_at", "updated_at")


class SkillCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating Skill."""

    class Meta:
        model = Skill
        fields = ("name", "category", "points")

    def validate_name(self, value: str) -> str:
        """Validate and normalize skill name."""
        slug = normalize_skill_name(value)
        if Skill.objects.filter(slug=slug).exists():
            raise serializers.ValidationError("A skill with this name already exists.")
        return value

    def validate_points(self, value: int) -> int:
        """Validate points range."""
        if not 1 <= value <= 100:
            raise serializers.ValidationError("Points must be between 1 and 100.")
        return value


class SkillUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating Skill."""

    class Meta:
        model = Skill
        fields = ("name", "category", "points")
        extra_kwargs = {
            "name": {"required": False},
            "category": {"required": False},
            "points": {"required": False},
        }

    def validate_name(self, value: str) -> str:
        """Validate and normalize skill name."""
        slug = normalize_skill_name(value)
        if Skill.objects.filter(slug=slug).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError("A skill with this name already exists.")
        return value

    def validate_points(self, value: int) -> int:
        """Validate points range."""
        if not 1 <= value <= 100:
            raise serializers.ValidationError("Points must be between 1 and 100.")
        return value


class CatalogImportSerializer(serializers.Serializer):
    """Serializer for catalog import endpoint."""

    TYPE_CHOICES = [
        ("universities", "Universities"),
        ("specialties", "Specialties"),
        ("skills", "Skills"),
    ]

    type = serializers.ChoiceField(choices=TYPE_CHOICES)
    file = serializers.FileField()

    def validate_file(self, value):
        """Validate file size and extension."""
        if value.size > 1024 * 1024:  # 1 MB
            raise serializers.ValidationError("File size exceeds 1 MB limit.")

        ext = value.name.lower().split(".")[-1] if "." in value.name else ""
        if ext not in ("csv", "json"):
            raise serializers.ValidationError(
                "Unsupported file format. Use .csv or .json"
            )

        return value
