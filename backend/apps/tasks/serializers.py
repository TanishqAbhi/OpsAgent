from rest_framework import serializers

from .models import ApprovalRequest, Notification, Task
from .services import validate_approval_payload


class TaskSerializer(serializers.ModelSerializer):
    assigned_to_name = serializers.CharField(
        source="assigned_to.full_name",
        read_only=True,
        default=None,
    )
    customer_name = serializers.CharField(
        source="customer.name",
        read_only=True,
        default=None,
    )
    created_by_username = serializers.CharField(
        source="created_by.username",
        read_only=True,
        default=None,
    )

    class Meta:
        model = Task
        fields = [
            "id",
            "title",
            "description",
            "status",
            "priority",
            "due_date",
            "assigned_to",
            "assigned_to_name",
            "customer",
            "customer_name",
            "created_by",
            "created_by_username",
            "completed_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_by", "completed_at", "created_at", "updated_at"]


class ApprovalRequestSerializer(serializers.ModelSerializer):
    requested_by_username = serializers.CharField(
        source="requested_by.username",
        read_only=True,
        default=None,
    )
    reviewed_by_username = serializers.CharField(
        source="reviewed_by.username",
        read_only=True,
        default=None,
    )

    class Meta:
        model = ApprovalRequest
        fields = [
            "id",
            "action_type",
            "title",
            "description",
            "payload",
            "status",
            "requested_by",
            "requested_by_username",
            "reviewed_by",
            "reviewed_by_username",
            "reviewed_at",
            "review_notes",
            "execution_result",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "status",
            "requested_by",
            "reviewed_by",
            "reviewed_at",
            "review_notes",
            "execution_result",
            "created_at",
            "updated_at",
        ]

    def validate(self, attrs):
        validate_approval_payload(attrs["action_type"], attrs["payload"])
        return attrs


class ApprovalDecisionSerializer(serializers.Serializer):
    review_notes = serializers.CharField(required=False, allow_blank=True, default="")


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "recipient", "title", "message", "is_read", "created_at"]
        read_only_fields = fields
