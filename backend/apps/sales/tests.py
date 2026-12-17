from datetime import timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.customers.models import Customer
from apps.employees.models import Employee
from apps.products.models import Product

from .models import Sale

User = get_user_model()


class SaleAPITests(APITestCase):
    def setUp(self):
        self.admin_user = User.objects.create_user(
            username="sale_admin",
            email="sale_admin@company.com",
            password="StrongPass123!",
            role=User.Role.ADMIN,
        )
        self.employee_user = User.objects.create_user(
            username="sale_emp",
            email="sale_emp@company.com",
            password="StrongPass123!",
            role=User.Role.EMPLOYEE,
        )
        self.customer = Customer.objects.create(
            name="Rahul Sharma",
            email="rahul.s@client.com",
            company="Sharma Logistics",
        )
        self.old_customer = Customer.objects.create(
            name="Dormant Client",
            email="dormant@client.com",
            company="Old Co",
        )
        self.employee = Employee.objects.create(
            employee_code="EMP-101",
            full_name="Ananya Roy",
            email="ananya@company.com",
            department="Sales",
            position="Sales Lead",
            monthly_sales_target=Decimal("10000.00"),
        )
        self.product_a = Product.objects.create(
            sku="SKU-100",
            name="AI Ops License",
            category="Software",
            unit_price=Decimal("500.00"),
            cost_price=Decimal("150.00"),
            stock_quantity=10,
        )
        self.product_b = Product.objects.create(
            sku="SKU-200",
            name="Onboarding Pack",
            category="Services",
            unit_price=Decimal("250.00"),
            cost_price=Decimal("50.00"),
            stock_quantity=5,
        )
        self.sales_url = reverse("sale-list")

    def test_create_sale_deducts_stock_and_calculates_totals(self):
        self.client.force_authenticate(user=self.employee_user)

        payload = {
            "customer": self.customer.id,
            "employee": self.employee.id,
            "paid_amount": "500.00",
            "items": [
                {"product": self.product_a.id, "quantity": 2},
                {"product": self.product_b.id, "quantity": 1},
            ],
        }
        response = self.client.post(self.sales_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["total_amount"], "1250.00")
        self.assertEqual(response.data["paid_amount"], "500.00")
        self.assertEqual(response.data["pending_amount"], "750.00")
        self.assertEqual(response.data["payment_status"], Sale.PaymentStatus.PARTIAL)

        self.product_a.refresh_from_db()
        self.product_b.refresh_from_db()
        self.assertEqual(self.product_a.stock_quantity, 8)
        self.assertEqual(self.product_b.stock_quantity, 4)

    def test_insufficient_stock_rejects_sale(self):
        self.client.force_authenticate(user=self.employee_user)

        response = self.client.post(
            self.sales_url,
            {
                "customer": self.customer.id,
                "items": [{"product": self.product_b.id, "quantity": 99}],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.product_b.refresh_from_db()
        self.assertEqual(self.product_b.stock_quantity, 5)

    def test_record_payment_and_admin_cancel_restores_stock(self):
        self.client.force_authenticate(user=self.employee_user)
        create_resp = self.client.post(
            self.sales_url,
            {
                "customer": self.customer.id,
                "employee": self.employee.id,
                "paid_amount": "200.00",
                "items": [{"product": self.product_a.id, "quantity": 2}],
            },
            format="json",
        )
        sale_id = create_resp.data["id"]

        pay_url = reverse("sale-record-payment", kwargs={"pk": sale_id})
        pay_resp = self.client.post(pay_url, {"amount": "800.00"}, format="json")
        self.assertEqual(pay_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(pay_resp.data["payment_status"], Sale.PaymentStatus.PAID)
        self.assertEqual(pay_resp.data["pending_amount"], "0.00")

        cancel_url = reverse("sale-cancel", kwargs={"pk": sale_id})
        emp_cancel = self.client.post(cancel_url)
        self.assertEqual(emp_cancel.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.admin_user)
        admin_cancel = self.client.post(cancel_url)
        self.assertEqual(admin_cancel.status_code, status.HTTP_200_OK)
        self.assertEqual(admin_cancel.data["status"], Sale.Status.CANCELLED)

        self.product_a.refresh_from_db()
        self.assertEqual(self.product_a.stock_quantity, 10)

    def test_sales_summary_and_customer_pending_inactive_filters(self):
        self.client.force_authenticate(user=self.employee_user)

        # Recent partial sale for Rahul
        self.client.post(
            self.sales_url,
            {
                "customer": self.customer.id,
                "employee": self.employee.id,
                "paid_amount": "300.00",
                "items": [{"product": self.product_a.id, "quantity": 1}],
            },
            format="json",
        )

        # Older sale (> 60 days ago) for Dormant Client
        self.client.post(
            self.sales_url,
            {
                "customer": self.old_customer.id,
                "sale_date": (timezone.now() - timedelta(days=90)).isoformat(),
                "paid_amount": "250.00",
                "items": [{"product": self.product_b.id, "quantity": 1}],
            },
            format="json",
        )

        summary_url = reverse("sale-summary")
        summary_resp = self.client.get(summary_url)
        self.assertEqual(summary_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(summary_resp.data["total_orders"], 2)
        self.assertEqual(summary_resp.data["total_revenue"], "750.00")
        self.assertEqual(summary_resp.data["total_collected"], "550.00")
        self.assertEqual(summary_resp.data["total_pending"], "200.00")

        pending_url = reverse("customer-pending-payments")
        pending_resp = self.client.get(pending_url)
        self.assertEqual(pending_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(pending_resp.data["count"], 1)
        self.assertEqual(pending_resp.data["results"][0]["name"], "Rahul Sharma")

        inactive_resp = self.client.get(f"{reverse('customer-list')}?inactive_days=60")
        self.assertEqual(inactive_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(inactive_resp.data["count"], 1)
        self.assertEqual(inactive_resp.data["results"][0]["name"], "Dormant Client")
