from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Customer

User = get_user_model()


class CustomerAPITests(APITestCase):
    def setUp(self):
        self.admin_user = User.objects.create_user(
            username="cust_admin",
            email="cust_admin@company.com",
            password="StrongPass123!",
            role=User.Role.ADMIN,
        )
        self.employee_user = User.objects.create_user(
            username="cust_emp",
            email="cust_emp@company.com",
            password="StrongPass123!",
            role=User.Role.EMPLOYEE,
        )
        self.customer = Customer.objects.create(
            name="Rahul Verma",
            email="rahul@acme.com",
            company="Acme Corp",
            phone="+91-9876543210",
            status=Customer.Status.ACTIVE,
        )
        self.list_url = reverse("customer-list")

    def test_unauthenticated_cannot_access_customers(self):
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_employee_can_create_and_update_but_cannot_delete(self):
        self.client.force_authenticate(user=self.employee_user)

        create_resp = self.client.post(
            self.list_url,
            {
                "name": "Neha Kapoor",
                "email": "NEHA@globex.com",
                "company": "Globex",
                "status": "active",
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_resp.data["email"], "neha@globex.com")

        detail_url = reverse("customer-detail", kwargs={"pk": self.customer.pk})
        patch_resp = self.client.patch(
            detail_url, {"company": "Acme Industries"}, format="json"
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)

        delete_resp = self.client.delete(detail_url)
        self.assertEqual(delete_resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_delete_customer_and_duplicate_email_fails(self):
        self.client.force_authenticate(user=self.admin_user)

        dup_resp = self.client.post(
            self.list_url,
            {"name": "Duplicate", "email": "RAHUL@acme.com"},
            format="json",
        )
        self.assertEqual(dup_resp.status_code, status.HTTP_400_BAD_REQUEST)

        detail_url = reverse("customer-detail", kwargs={"pk": self.customer.pk})
        delete_resp = self.client.delete(detail_url)
        self.assertEqual(delete_resp.status_code, status.HTTP_204_NO_CONTENT)
