from decimal import Decimal
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.customers.models import Customer
from apps.employees.models import Employee
from apps.products.models import Product
from apps.sales.models import Sale, SaleItem
from apps.tasks.models import Task

User = get_user_model()


class ReportsAPITests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="rep_user",
            email="rep_user@company.com",
            password="StrongPass123!",
            role=User.Role.ADMIN,
        )
        self.customer = Customer.objects.create(
            name="Meera Iyer",
            email="meera@client.com",
            company="Iyer Tech",
        )
        self.employee = Employee.objects.create(
            employee_code="EMP-R1",
            full_name="Suresh Kumar",
            email="suresh@company.com",
            department="Sales",
            position="Manager",
            monthly_sales_target=Decimal("5000.00"),
        )
        self.product = Product.objects.create(
            sku="PRD-R1",
            name="Enterprise AI Seat",
            category="Software",
            unit_price=Decimal("1000.00"),
            cost_price=Decimal("250.00"),
            stock_quantity=20,
        )
        sale = Sale.objects.create(
            invoice_number="INV-REP-001",
            customer=self.customer,
            employee=self.employee,
            status=Sale.Status.COMPLETED,
            payment_status=Sale.PaymentStatus.PARTIAL,
            total_amount=Decimal("2000.00"),
            paid_amount=Decimal("1200.00"),
            created_by=self.user,
        )
        SaleItem.objects.create(
            sale=sale,
            product=self.product,
            quantity=2,
            unit_price=Decimal("1000.00"),
            line_total=Decimal("2000.00"),
        )
        Task.objects.create(
            title="Renewal check-in",
            assigned_to=self.employee,
            customer=self.customer,
            status=Task.Status.COMPLETED,
            created_by=self.user,
        )
        self.client.force_authenticate(user=self.user)

    def test_sales_report_json_csv_and_pdf(self):
        url = reverse("report-sales")

        for period in ("daily", "weekly", "monthly"):
            resp = self.client.get(f"{url}?period={period}")
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertEqual(resp.data["summary"]["total_revenue"], "2000.00")

        csv_resp = self.client.get(f"{url}?period=monthly&export=csv")
        self.assertEqual(csv_resp.status_code, status.HTTP_200_OK)
        self.assertIn("text/csv", csv_resp["Content-Type"])
        self.assertIn("2000.00", csv_resp.content.decode("utf-8"))

        pdf_resp = self.client.get(f"{url}?period=monthly&export=pdf")
        self.assertEqual(pdf_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(pdf_resp["Content-Type"], "application/pdf")
        self.assertTrue(pdf_resp.content.startswith(b"%PDF"))

    def test_customer_product_and_employee_reports(self):
        cust_resp = self.client.get(reverse("report-customers"))
        self.assertEqual(cust_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(cust_resp.data["rows"][0]["pending_balance"], "800.00")

        prod_resp = self.client.get(reverse("report-products"))
        self.assertEqual(prod_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(prod_resp.data["rows"][0]["units_sold"], 2)
        self.assertEqual(prod_resp.data["rows"][0]["estimated_profit"], "1500.00")

        emp_resp = self.client.get(reverse("report-employees"))
        self.assertEqual(emp_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(emp_resp.data["rows"][0]["total_sales"], 1)
        self.assertEqual(emp_resp.data["rows"][0]["completed_tasks"], 1)
