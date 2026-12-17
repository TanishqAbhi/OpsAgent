from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import ApprovalRequestViewSet, NotificationViewSet, TaskViewSet

router = DefaultRouter()
router.register("approvals", ApprovalRequestViewSet, basename="approval-request")
router.register("notifications", NotificationViewSet, basename="notification")
router.register("", TaskViewSet, basename="task")

urlpatterns = [
    path("", include(router.urls)),
]
