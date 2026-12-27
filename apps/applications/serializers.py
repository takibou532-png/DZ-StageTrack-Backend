"""Applications serializers for DZ-StageTrack.

Serialization for applications app.
"""

from rest_framework import serializers

from apps.applications.models import Application, ApplicationStatus, ApplicationStatusHistory


class ApplicationCreateSerializer(serializers.Serializer):
    """Serializer for creating an application (student side).

    Only cover_letter is writable; status and match_score are
    assigned by the system (never writable by students).
    """

    cover_letter = serializers.CharField(
        required=False, allow_blank=True, max_length=3000
    )


class ApplicationStatusUpdateSerializer(serializers.Serializer):
    """Serializer for PATCH /applications/{id}/status.

    `status` is a plain string here; the service validates it against
    the transition table and raises InvalidTransition (409) otherwise.
    """

    status = serializers.CharField()
    note = serializers.CharField(required=False, allow_blank=True)


class ApplicationStudentSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    email = serializers.CharField()


class ApplicationOfferSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    title = serializers.CharField()


class ApplicationHistorySerializer(serializers.ModelSerializer):
    """Serializer for an ApplicationStatusHistory row."""

    changed_by = serializers.CharField(source="changed_by.email")

    class Meta:
        model = ApplicationStatusHistory
        fields = ["id", "from_status", "to_status", "changed_by", "note", "created_at"]


class ApplicationDetailSerializer(serializers.Serializer):
    """Detailed application representation (includes history)."""

    id = serializers.UUIDField()
    student = ApplicationStudentSerializer()
    offer = ApplicationOfferSerializer()
    status = serializers.ChoiceField(choices=ApplicationStatus.choices)
    match_score = serializers.DecimalField(
        max_digits=5, decimal_places=2, allow_null=True, read_only=True
    )
    cover_letter = serializers.CharField()
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()
    history = ApplicationHistorySerializer(many=True)


class ApplicationListSerializer(serializers.Serializer):
    """Compact application representation for lists."""

    id = serializers.UUIDField()
    status = serializers.ChoiceField(choices=ApplicationStatus.choices)
    match_score = serializers.DecimalField(
        max_digits=5, decimal_places=2, allow_null=True
    )
    offer = ApplicationOfferSerializer()
    created_at = serializers.DateTimeField()
