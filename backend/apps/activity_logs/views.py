from rest_framework import filters, viewsets

from apps.accounts.permissions import IsEmployeeOrAdmin

from .models import ActivityLog
from .serializers import ActivityLogSerializer


class ActivityLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ActivityLogSerializer
    permission_classes = [IsEmployeeOrAdmin]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["action", "target_type", "target_id", "user__username"]
    ordering_fields = ["created_at", "action", "status"]
    ordering = ["-created_at"]

    def get_queryset(self):
        queryset = ActivityLog.objects.select_related("user")
        if not self.request.user.is_admin_role:
            queryset = queryset.filter(user=self.request.user)

        action_param = self.request.query_params.get("action")
        if action_param:
            queryset = queryset.filter(action__icontains=action_param.strip())

        actor_type = self.request.query_params.get("actor_type")
        if actor_type:
            queryset = queryset.filter(actor_type=actor_type)

        status_param = self.request.query_params.get("status")
        if status_param:
            queryset = queryset.filter(status=status_param)

        target_type = self.request.query_params.get("target_type")
        if target_type:
            queryset = queryset.filter(target_type=target_type)

        start_date = self.request.query_params.get("start_date")
        if start_date:
            queryset = queryset.filter(created_at__date__gte=start_date)

        end_date = self.request.query_params.get("end_date")
        if end_date:
            queryset = queryset.filter(created_at__date__lte=end_date)

        return queryset
