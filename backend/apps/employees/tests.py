from decimal import Decimal
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Employee

User = get_user_model()


class EmployeeAPITests(APITestCase):
    def setUp(self):
        self.admin_user = User.objects.create_user(
            username="emp_admin",
            email="emp_admin@company.com",
            password="StrongPass123!",
            role=User.Role.ADMIN,
        )
        self.employee_user = User.objects.create_user(
            username="emp_staff",
            email="emp_staff@company.com",
            password="StrongPass123!",
            role=User.Role.EMPLOYEE,
        )
        self.employee = Employee.objects.create(
            employee_code="EMP-001",
            full_name="Priya Nair",
            email="priya@company.com",
            department="Sales",
            position="Account Executive",
            monthly_sales_target=Decimal("50000.00"),
        )
        self.list_url = reverse("employee-list")

    def test_unauthenticated_access_blocked(self):
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_employee_can_view_but_cannot_create_or_delete(self):
        self.client.force_authenticate(user=self.employee_user)

        list_resp = self.client.get(self.list_url)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)

        create_resp = self.client.post(
            self.list_url,
            {
                "employee_code": "EMP-002",
                "full_name": "Karan Mehta",
                "email": "karan@company.com",
                "department": "Support",
                "position": "Specialist",
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_403_FORBIDDEN)

        detail_url = reverse("employee-detail", kwargs={"pk": self.employee.pk})
        delete_resp = self.client.delete(detail_url)
        self.assertEqual(delete_resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_create_update_and_view_performance(self):
        self.client.force_authenticate(user=self.admin_user)

        create_resp = self.client.post(
            self.list_url,
            {
                "employee_code": "emp-002",
                "full_name": "Karan Mehta",
                "email": "KARAN@company.com",
                "department": "Sales",
                "position": "Sales Rep",
                "monthly_sales_target": "25000.00",
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_resp.data["employee_code"], "EMP-002")
        self.assertEqual(create_resp.data["email"], "karan@company.com")

        perf_url = reverse("employee-performance", kwargs={"pk": self.employee.pk})
        perf_resp = self.client.get(perf_url)
        self.assertEqual(perf_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(perf_resp.data["total_sales"], 0)
        self.assertEqual(perf_resp.data["total_revenue"], "0.00")
