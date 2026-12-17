from decimal import Decimal
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Product

User = get_user_model()


class ProductAPITests(APITestCase):
    def setUp(self):
        self.admin_user = User.objects.create_user(
            username="prod_admin",
            email="prod_admin@company.com",
            password="StrongPass123!",
            role=User.Role.ADMIN,
        )
        self.employee_user = User.objects.create_user(
            username="prod_emp",
            email="prod_emp@company.com",
            password="StrongPass123!",
            role=User.Role.EMPLOYEE,
        )
        self.product = Product.objects.create(
            sku="PRD-001",
            name="Enterprise Analytics Suite",
            category="Software",
            unit_price=Decimal("499.00"),
            cost_price=Decimal("100.00"),
            stock_quantity=8,
            low_stock_threshold=10,
        )
        self.list_url = reverse("product-list")

    def test_employee_can_read_but_cannot_create_product(self):
        self.client.force_authenticate(user=self.employee_user)

        list_resp = self.client.get(self.list_url)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)

        create_resp = self.client.post(
            self.list_url,
            {
                "sku": "PRD-002",
                "name": "Cloud Connector",
                "category": "Software",
                "unit_price": "199.00",
                "stock_quantity": 25,
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_create_product_and_validation_enforced(self):
        self.client.force_authenticate(user=self.admin_user)

        invalid_resp = self.client.post(
            self.list_url,
            {
                "sku": "PRD-002",
                "name": "Invalid Price Item",
                "category": "Software",
                "unit_price": "0.00",
                "stock_quantity": 10,
            },
            format="json",
        )
        self.assertEqual(invalid_resp.status_code, status.HTTP_400_BAD_REQUEST)

        create_resp = self.client.post(
            self.list_url,
            {
                "sku": "prd-002",
                "name": "Cloud Connector",
                "category": "Software",
                "unit_price": "199.00",
                "stock_quantity": 25,
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_resp.data["sku"], "PRD-002")

        low_stock_resp = self.client.get(f"{self.list_url}?low_stock=true")
        self.assertEqual(low_stock_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(low_stock_resp.data["count"], 1)
        self.assertEqual(low_stock_resp.data["results"][0]["sku"], "PRD-001")
