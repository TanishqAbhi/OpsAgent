from decimal import Decimal
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from langchain_core.messages import AIMessage
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.activity_logs.models import ActivityLog
from apps.activity_logs.services import log_activity
from apps.customers.models import Customer
from apps.employees.models import Employee
from apps.products.models import Product
from apps.sales.models import Sale, SaleItem
from apps.tasks.models import ApprovalRequest, Task

User = get_user_model()


class HealthCheckTests(TestCase):
    def test_health_endpoint_returns_ok(self):
        client = APIClient()
        response = client.get("/api/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "status": "ok",
                "service": "ai-business-ops-backend",
            },
        )


class DashboardAnalyticsTests(APITestCase):
    def setUp(self):
        self.admin_user = User.objects.create_user(
            username="dash_admin",
            email="dash_admin@company.com",
            password="StrongPass123!",
            role=User.Role.ADMIN,
        )
        self.customer = Customer.objects.create(
            name="Vikram Rao",
            email="vikram@client.com",
        )
        self.employee = Employee.objects.create(
            employee_code="EMP-D1",
            full_name="Sneha Verma",
            email="sneha@company.com",
            department="Sales",
            position="Lead",
        )
        self.low_stock_product = Product.objects.create(
            sku="PRD-LOW",
            name="Analytics Add-on",
            category="Software",
            unit_price=Decimal("400.00"),
            stock_quantity=3,
            low_stock_threshold=5,
        )
        sale = Sale.objects.create(
            invoice_number="INV-DASH-1",
            customer=self.customer,
            employee=self.employee,
            status=Sale.Status.COMPLETED,
            payment_status=Sale.PaymentStatus.PARTIAL,
            total_amount=Decimal("800.00"),
            paid_amount=Decimal("500.00"),
            created_by=self.admin_user,
        )
        SaleItem.objects.create(
            sale=sale,
            product=self.low_stock_product,
            quantity=2,
            unit_price=Decimal("400.00"),
            line_total=Decimal("800.00"),
        )
        Task.objects.create(
            title="Follow up payment",
            status=Task.Status.PENDING,
            created_by=self.admin_user,
        )
        Task.objects.create(
            title="Onboarding call",
            status=Task.Status.COMPLETED,
            created_by=self.admin_user,
        )
        ApprovalRequest.objects.create(
            action_type=ApprovalRequest.ActionType.CREATE_TASK,
            title="Pending approval item",
            payload={"title": "Demo task"},
            requested_by=self.admin_user,
        )
        log_activity(user=self.admin_user, action="sale_recorded", target_type="sale")

    def test_dashboard_requires_auth_and_returns_real_metrics(self):
        url = reverse("dashboard-overview")
        self.assertEqual(self.client.get(url).status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(user=self.admin_user)
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        summary = resp.data["summary"]
        self.assertEqual(summary["total_revenue"], "800.00")
        self.assertEqual(summary["total_pending_payments"], "300.00")
        self.assertEqual(summary["customers_with_pending_payments"], 1)
        self.assertEqual(summary["total_sales"], 1)
        self.assertEqual(summary["low_stock_products_count"], 1)
        self.assertEqual(summary["pending_tasks"], 1)
        self.assertEqual(summary["completed_tasks"], 1)
        self.assertEqual(summary["pending_approvals"], 1)

        self.assertEqual(len(resp.data["top_products"]), 1)
        self.assertEqual(resp.data["top_products"][0]["sku"], "PRD-LOW")
        self.assertEqual(len(resp.data["recent_transactions"]), 1)
        self.assertEqual(len(resp.data["recent_activities"]), 1)


class _E2EFakeLLM:
    def __init__(self, responses):
        self._responses = list(responses)

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        return self._responses.pop(0) if self._responses else AIMessage(content="Done.")


class EndToEndBusinessWorkflowTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.admin_user = User.objects.create_user(
            username="e2e_admin",
            email="e2e_admin@company.com",
            password="AdminPass123!",
            role=User.Role.ADMIN,
        )

    def test_full_enterprise_lifecycle_with_jwt_and_approvals(self):
        # 1. Public employee registration + JWT issuance
        reg_resp = self.client.post(
            reverse("account-register"),
            {
                "username": "e2e_emp",
                "email": "e2e_emp@company.com",
                "password": "EmpPassword123!",
                "password_confirm": "EmpPassword123!",
                "first_name": "Rohan",
                "last_name": "Das",
            },
            format="json",
        )
        self.assertEqual(reg_resp.status_code, status.HTTP_201_CREATED)
        emp_access = reg_resp.data["access"]
        emp_refresh = reg_resp.data["refresh"]
        emp_user_id = reg_resp.data["user"]["id"]

        # 2. Admin login
        admin_login = self.client.post(
            reverse("account-login"),
            {"username": "e2e_admin", "password": "AdminPass123!"},
            format="json",
        )
        self.assertEqual(admin_login.status_code, status.HTTP_200_OK)
        admin_access = admin_login.data["access"]

        # 3. Admin creates Employee profile + Product
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {admin_access}")
        emp_create = self.client.post(
            reverse("employee-list"),
            {
                "user": emp_user_id,
                "employee_code": "EMP-E2E",
                "full_name": "Rohan Das",
                "email": "e2e_emp@company.com",
                "department": "Sales",
                "position": "Executive",
                "monthly_sales_target": "5000.00",
            },
            format="json",
        )
        self.assertEqual(emp_create.status_code, status.HTTP_201_CREATED)
        employee_id = emp_create.data["id"]

        prod_create = self.client.post(
            reverse("product-list"),
            {
                "sku": "E2E-100",
                "name": "Enterprise AI Pack",
                "category": "Software",
                "unit_price": "1000.00",
                "cost_price": "300.00",
                "stock_quantity": 10,
            },
            format="json",
        )
        self.assertEqual(prod_create.status_code, status.HTTP_201_CREATED)
        product_id = prod_create.data["id"]

        # 4. Employee creates Customer, records partial Sale, pays remainder
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {emp_access}")
        cust_create = self.client.post(
            reverse("customer-list"),
            {
                "name": "Rahul E2E",
                "email": "rahul.e2e@client.com",
                "company": "E2E Logistics",
            },
            format="json",
        )
        self.assertEqual(cust_create.status_code, status.HTTP_201_CREATED)
        customer_id = cust_create.data["id"]

        sale_create = self.client.post(
            reverse("sale-list"),
            {
                "customer": customer_id,
                "employee": employee_id,
                "paid_amount": "1000.00",
                "items": [{"product": product_id, "quantity": 3}],
            },
            format="json",
        )
        self.assertEqual(sale_create.status_code, status.HTTP_201_CREATED)
        self.assertEqual(sale_create.data["total_amount"], "3000.00")
        self.assertEqual(sale_create.data["payment_status"], "partial")

        prod_detail = self.client.get(
            reverse("product-detail", kwargs={"pk": product_id})
        )
        self.assertEqual(prod_detail.data["stock_quantity"], 7)

        pay_resp = self.client.post(
            reverse("sale-record-payment", kwargs={"pk": sale_create.data["id"]}),
            {"amount": "2000.00"},
            format="json",
        )
        self.assertEqual(pay_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(pay_resp.data["payment_status"], "paid")

        # 5. AI chat proposes follow-up task (routes through Human Approval)
        fake_llm = _E2EFakeLLM(
            [
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "create_task_approval",
                            "args": {
                                "title": "Onboarding call with Rahul E2E",
                                "customer_name": "Rahul E2E",
                                "assigned_to_name": "Rohan Das",
                                "priority": "high",
                            },
                            "id": "call_e2e_1",
                            "type": "tool_call",
                        }
                    ],
                    usage_metadata={"input_tokens": 40, "output_tokens": 20, "total_tokens": 60},
                ),
                AIMessage(
                    content="Submitted approval request for onboarding call with Rahul E2E.",
                    usage_metadata={"input_tokens": 60, "output_tokens": 20, "total_tokens": 80},
                ),
            ]
        )
        with patch(
            "apps.ai_assistant.agent.get_chat_llm",
            return_value=(fake_llm, "gemini", "gemini-2.5-flash"),
        ):
            chat_resp = self.client.post(
                reverse("ai-chat"),
                {"message": "Create onboarding task for Rahul E2E assigned to Rohan Das"},
                format="json",
            )
        self.assertEqual(chat_resp.status_code, status.HTTP_200_OK)
        self.assertIn("approval", chat_resp.data["structured_data"], msg=repr(chat_resp.data))
        approval_id = chat_resp.data["structured_data"]["approval"]["approval_request_id"]
        self.assertEqual(Task.objects.count(), 0)

        # Employee cannot approve
        approve_url = reverse("approval-request-approve", kwargs={"pk": approval_id})
        self.assertEqual(
            self.client.post(approve_url, {}, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # 6. Admin approves -> Task created & ActivityLog saved
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {admin_access}")
        admin_approve = self.client.post(approve_url, {}, format="json")
        self.assertEqual(admin_approve.status_code, status.HTTP_200_OK)
        task_id = admin_approve.data["execution_result"]["task_id"]

        # 7. Employee completes assigned task
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {emp_access}")
        complete_resp = self.client.patch(
            reverse("task-detail", kwargs={"pk": task_id}),
            {"status": Task.Status.COMPLETED},
            format="json",
        )
        self.assertEqual(complete_resp.status_code, status.HTTP_200_OK)

        # 8. Reports (CSV & PDF) + Dashboard Overview
        csv_resp = self.client.get(f"{reverse('report-sales')}?period=monthly&export=csv")
        self.assertEqual(csv_resp.status_code, status.HTTP_200_OK)
        pdf_resp = self.client.get(f"{reverse('report-sales')}?period=monthly&export=pdf")
        self.assertEqual(pdf_resp.status_code, status.HTTP_200_OK)

        dash_resp = self.client.get(reverse("dashboard-overview"))
        self.assertEqual(dash_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(dash_resp.data["summary"]["total_revenue"], "3000.00")
        self.assertEqual(dash_resp.data["summary"]["completed_tasks"], 1)

        # 9. JWT refresh rotation + logout blacklisting
        refresh_resp = self.client.post(
            reverse("token-refresh"), {"refresh": emp_refresh}, format="json"
        )
        self.assertEqual(refresh_resp.status_code, status.HTTP_200_OK)
        new_emp_access = refresh_resp.data["access"]
        new_emp_refresh = refresh_resp.data["refresh"]

        # Old refresh token was rotated & blacklisted
        old_refresh_retry = self.client.post(
            reverse("token-refresh"), {"refresh": emp_refresh}, format="json"
        )
        self.assertEqual(old_refresh_retry.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {new_emp_access}")
        logout_resp = self.client.post(
            reverse("account-logout"), {"refresh": new_emp_refresh}, format="json"
        )
        self.assertEqual(logout_resp.status_code, status.HTTP_200_OK)

        post_logout_refresh = self.client.post(
            reverse("token-refresh"), {"refresh": new_emp_refresh}, format="json"
        )
        self.assertEqual(post_logout_refresh.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertTrue(ActivityLog.objects.filter(action="approval_approved").exists())
