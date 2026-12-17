from django.contrib import admin

from .models import ActivityLog


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = (
        "created_at",
        "user",
        "actor_type",
        "action",
        "target_type",
        "target_id",
        "status",
    )
    list_filter = ("actor_type", "status", "target_type")
    search_fields = ("action", "target_id", "user__username")
    readonly_fields = (
        "user",
        "actor_type",
        "action",
        "target_type",
        "target_id",
        "status",
        "details",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
