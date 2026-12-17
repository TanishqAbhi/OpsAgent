from django.db.models import Q
from django.utils import timezone
from rest_framework import filters, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.accounts.permissions import IsAdminRole, IsEmployeeOrAdmin
from apps.activity_logs.services import log_activity

from .models import ApprovalRequest, Notification, Task
from .serializers import (
    ApprovalDecisionSerializer,
    ApprovalRequestSerializer,
    NotificationSerializer,
    TaskSerializer,
)
from .services import approve_and_execute_request, reject_approval_request


class TaskViewSet(viewsets.ModelViewSet):
    serializer_class = TaskSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["title", "description", "customer__name", "assigned_to__full_name"]
    ordering_fields = ["due_date", "priority", "status", "created_at"]
    ordering = ["-created_at"]

    def get_permissions(self):
        if self.action == "destroy":
            return [IsAdminRole()]
        return [IsEmployeeOrAdmin()]

    def get_queryset(self):
        queryset = Task.objects.select_related(
            "assigned_to", "assigned_to__user", "customer", "created_by"
        )
        user = self.request.user
        if not user.is_admin_role:
            queryset = queryset.filter(
                Q(assigned_to__user=user) | Q(created_by=user)
            )

        status_param = self.request.query_params.get("status")
        if status_param:
            queryset = queryset.filter(status=status_param)

        priority = self.request.query_params.get("priority")
        if priority:
            queryset = queryset.filter(priority=priority)

        assigned_to = self.request.query_params.get("assigned_to")
        if assigned_to and assigned_to.isdigit():
            queryset = queryset.filter(assigned_to_id=int(assigned_to))

        customer_id = self.request.query_params.get("customer")
        if customer_id and customer_id.isdigit():
            queryset = queryset.filter(customer_id=int(customer_id))

        return queryset

    def perform_create(self, serializer):
        user = self.request.user
        assigned_to = serializer.validated_data.get("assigned_to")
        if (
            not user.is_admin_role
            and assigned_to is not None
            and assigned_to.user_id != user.id
        ):
            raise PermissionDenied(
                "Employees can only assign tasks to themselves or leave them unassigned."
            )

        completed_at = (
            timezone.now()
            if serializer.validated_data.get("status") == Task.Status.COMPLETED
            else None
        )
        task = serializer.save(created_by=user, completed_at=completed_at)
        log_activity(
            user=user,
            action="task_created",
            target_type="task",
            target_id=task.id,
            details={"title": task.title, "priority": task.priority},
        )

    def perform_update(self, serializer):
        user = self.request.user
        task = self.get_object()
        if (
            not user.is_admin_role
            and "assigned_to" in serializer.validated_data
            and serializer.validated_data["assigned_to"] != task.assigned_to
        ):
            raise PermissionDenied("Only admins can reassign tasks.")

        new_status = serializer.validated_data.get("status", task.status)
        completed_at = task.completed_at
        if new_status == Task.Status.COMPLETED and task.status != Task.Status.COMPLETED:
            completed_at = timezone.now()
        elif new_status != Task.Status.COMPLETED:
            completed_at = None

        updated = serializer.save(completed_at=completed_at)
        log_activity(
            user=user,
            action="task_updated",
            target_type="task",
            target_id=updated.id,
            details={"status": updated.status, "priority": updated.priority},
        )

    def perform_destroy(self, instance):
        task_id = instance.id
        title = instance.title
        instance.delete()
        log_activity(
            user=self.request.user,
            action="task_deleted",
            target_type="task",
            target_id=task_id,
            details={"title": title},
        )


class ApprovalRequestViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = ApprovalRequestSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["title", "description", "action_type", "requested_by__username"]
    ordering_fields = ["created_at", "status", "reviewed_at"]
    ordering = ["-created_at"]

    def get_permissions(self):
        if self.action in ("approve", "reject"):
            return [IsAdminRole()]
        return [IsEmployeeOrAdmin()]

    def get_queryset(self):
        queryset = ApprovalRequest.objects.select_related(
            "requested_by", "reviewed_by"
        )
        if not self.request.user.is_admin_role:
            queryset = queryset.filter(requested_by=self.request.user)

        status_param = self.request.query_params.get("status")
        if status_param:
            queryset = queryset.filter(status=status_param)

        action_type = self.request.query_params.get("action_type")
        if action_type:
            queryset = queryset.filter(action_type=action_type)

        return queryset

    def perform_create(self, serializer):
        approval = serializer.save(requested_by=self.request.user)
        log_activity(
            user=self.request.user,
            action="approval_requested",
            target_type="approval_request",
            target_id=approval.id,
            details={"action_type": approval.action_type, "title": approval.title},
        )

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        approval = self.get_object()
        serializer = ApprovalDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = approve_and_execute_request(
            approval,
            admin_user=request.user,
            review_notes=serializer.validated_data["review_notes"],
        )
        code = (
            status.HTTP_200_OK
            if updated.status == ApprovalRequest.Status.APPROVED
            else status.HTTP_400_BAD_REQUEST
        )
        return Response(ApprovalRequestSerializer(updated).data, status=code)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        approval = self.get_object()
        serializer = ApprovalDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = reject_approval_request(
            approval,
            admin_user=request.user,
            review_notes=serializer.validated_data["review_notes"],
        )
        return Response(ApprovalRequestSerializer(updated).data)


class NotificationViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [IsEmployeeOrAdmin]

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user)

    @action(detail=True, methods=["post"], url_path="mark-read")
    def mark_read(self, request, pk=None):
        notification = self.get_object()
        notification.is_read = True
        notification.save(update_fields=["is_read"])
        return Response(NotificationSerializer(notification).data)
