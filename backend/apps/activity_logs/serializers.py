from rest_framework import serializers

from .models import ActivityLog


class ActivityLogSerializer(serializers.ModelSerializer):
    username = serializers.CharField(
        source="user.username",
        read_only=True,
        default=None,
    )

    class Meta:
        model = ActivityLog
        fields = [
            "id",
            "user",
            "username",
            "actor_type",
            "action",
            "target_type",
            "target_id",
            "status",
            "details",
            "created_at",
        ]
        read_only_fields = fields
