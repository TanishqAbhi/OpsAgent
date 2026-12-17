from django.contrib import admin

from .models import ApprovalRequest, Notification, Task


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("title", "status", "priority", "assigned_to", "customer", "due_date")
    list_filter = ("status", "priority")
    search_fields = ("title", "description")


@admin.register(ApprovalRequest)
class ApprovalRequestAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "action_type",
        "status",
        "requested_by",
        "reviewed_by",
        "created_at",
    )
    list_filter = ("status", "action_type")
    search_fields = ("title", "description")


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("title", "recipient", "is_read", "created_at")
    list_filter = ("is_read",)
