from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import ActivityLog
from .services import log_activity

User = get_user_model()


class ActivityLogAPITests(APITestCase):
    def setUp(self):
        self.admin_user = User.objects.create_user(
            username="log_admin",
            email="log_admin@company.com",
            password="StrongPass123!",
            role=User.Role.ADMIN,
        )
        self.emp_a = User.objects.create_user(
            username="log_emp_a",
            email="log_emp_a@company.com",
            password="StrongPass123!",
            role=User.Role.EMPLOYEE,
        )
        self.emp_b = User.objects.create_user(
            username="log_emp_b",
            email="log_emp_b@company.com",
            password="StrongPass123!",
            role=User.Role.EMPLOYEE,
        )
        self.log_a = log_activity(
            user=self.emp_a,
            action="task_updated",
            target_type="task",
            target_id="1",
        )
        self.log_b = log_activity(
            user=self.emp_b,
            action="customer_updated",
            target_type="customer",
            target_id="2",
        )
        self.list_url = reverse("activity-log-list")

    def test_employee_sees_only_own_logs_and_cannot_modify(self):
        self.client.force_authenticate(user=self.emp_a)

        list_resp = self.client.get(self.list_url)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data["count"], 1)
        self.assertEqual(list_resp.data["results"][0]["action"], "task_updated")

        post_resp = self.client.post(
            self.list_url, {"action": "fake_action"}, format="json"
        )
        self.assertEqual(post_resp.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

        detail_url = reverse("activity-log-detail", kwargs={"pk": self.log_a.pk})
        patch_resp = self.client.patch(detail_url, {"action": "tampered"}, format="json")
        self.assertEqual(patch_resp.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

        delete_resp = self.client.delete(detail_url)
        self.assertEqual(delete_resp.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_admin_sees_all_activity_logs(self):
        self.client.force_authenticate(user=self.admin_user)
        list_resp = self.client.get(self.list_url)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data["count"], 2)
