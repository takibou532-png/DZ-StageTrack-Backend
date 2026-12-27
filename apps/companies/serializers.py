"""Company serializers for DZ-StageTrack.

Serialization for companies app.
"""

from rest_framework import serializers

from apps.companies.models import CompanyProfile


class CompanyProfileSerializer(serializers.ModelSerializer):
    """Serializer for CompanyProfile model."""

    class Meta:
        model = CompanyProfile
        fields = (
            "id",
            "name",
            "sector",
            "wilaya",
            "description",
            "website",
            "logo_url",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "created_at",
            "updated_at",
        )


class CompanyProfileUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating CompanyProfile."""

    class Meta:
        model = CompanyProfile
        fields = (
            "name",
            "sector",
            "wilaya",
            "description",
            "website",
            "logo_url",
        )
        extra_kwargs = {
            "name": {"required": False},
            "sector": {"required": False},
            "wilaya": {"required": False},
            "description": {"required": False},
            "website": {"required": False},
            "logo_url": {"required": False},
        }
