from django.contrib import admin
from django.urls import include, path
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request):
    return Response(
        {
            "status": "ok",
            "service": "ai-business-ops-backend",
        }
    )


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
    path("api/accounts/", include("apps.accounts.urls")),
    path("api/dashboard/", include("apps.dashboard.urls")),
    path("api/customers/", include("apps.customers.urls")),
    path("api/products/", include("apps.products.urls")),
    path("api/sales/", include("apps.sales.urls")),
    path("api/employees/", include("apps.employees.urls")),
    path("api/tasks/", include("apps.tasks.urls")),
    path("api/reports/", include("apps.reports.urls")),
    path("api/ai/", include("apps.ai_assistant.urls")),
    path("api/activity-logs/", include("apps.activity_logs.urls")),
]
