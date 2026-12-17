from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from langchain_core.messages import AIMessage
from rest_framework import status
from rest_framework.test import APITestCase

from apps.activity_logs.models import ActivityLog
from apps.customers.models import Customer
from apps.employees.models import Employee
from apps.products.models import Product
from apps.sales.models import Sale, SaleItem
from apps.tasks.models import ApprovalRequest, Task

from .llm import (
    LLMConfigurationError,
    LLMExecutionError,
    LLMRateLimitError,
    classify_llm_error,
    get_chat_llm,
)
from .models import AIUsageLog, Conversation
from .sql_assistant import SQLValidationError, execute_safe_sql, validate_sql_query
from .tools import build_business_tools

User = get_user_model()


class FakeToolCallingLLM:
    """Minimal LangChain-compatible fake chat model for testing LangGraph tool calling."""

    def __init__(self, responses):
        self._responses = list(responses)

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        if not self._responses:
            return AIMessage(content="Done.")
        return self._responses.pop(0)


class AIAssistantPhase5Tests(APITestCase):
    def setUp(self):
        cache.clear()
        self.admin_user = User.objects.create_user(
            username="ai_admin",
            email="ai_admin@company.com",
            password="StrongPass123!",
            role=User.Role.ADMIN,
        )
        self.employee_user = User.objects.create_user(
            username="ai_emp",
            email="ai_emp@company.com",
            password="StrongPass123!",
            role=User.Role.EMPLOYEE,
        )
        self.customer = Customer.objects.create(
            name="Rahul Sharma",
            email="rahul.ai@client.com",
            company="Sharma Enterprises",
        )
        self.dormant_customer = Customer.objects.create(
            name="Old Account",
            email="old@client.com",
            company="Legacy Ltd",
        )
        self.employee = Employee.objects.create(
            user=self.employee_user,
            employee_code="EMP-AI1",
            full_name="Kavya Menon",
            email="kavya@company.com",
            department="Sales",
            position="Account Manager",
            monthly_sales_target=Decimal("10000.00"),
        )
        self.product = Product.objects.create(
            sku="AI-PRD-1",
            name="AI Ops Pro",
            category="Software",
            unit_price=Decimal("1500.00"),
            cost_price=Decimal("400.00"),
            stock_quantity=4,
            low_stock_threshold=5,
        )
        sale = Sale.objects.create(
            invoice_number="INV-AI-001",
            customer=self.customer,
            employee=self.employee,
            status=Sale.Status.COMPLETED,
            payment_status=Sale.PaymentStatus.PARTIAL,
            total_amount=Decimal("3000.00"),
            paid_amount=Decimal("1000.00"),
            created_by=self.admin_user,
        )
        SaleItem.objects.create(
            sale=sale,
            product=self.product,
            quantity=2,
            unit_price=Decimal("1500.00"),
            line_total=Decimal("3000.00"),
        )
        old_sale = Sale.objects.create(
            invoice_number="INV-AI-OLD",
            customer=self.dormant_customer,
            sale_date=timezone.now() - timedelta(days=90),
            status=Sale.Status.COMPLETED,
            payment_status=Sale.PaymentStatus.PAID,
            total_amount=Decimal("500.00"),
            paid_amount=Decimal("500.00"),
            created_by=self.admin_user,
        )
        SaleItem.objects.create(
            sale=old_sale,
            product=self.product,
            quantity=1,
            unit_price=Decimal("500.00"),
            line_total=Decimal("500.00"),
        )

    def test_sql_validator_allows_safe_select_and_blocks_dangerous_queries(self):
        safe_sql = (
            "SELECT c.name, SUM(s.total_amount) AS total_spent "
            "FROM customers_customer c "
            "JOIN sales_sale s ON s.customer_id = c.id "
            "WHERE s.status != 'cancelled' "
            "GROUP BY c.id, c.name ORDER BY total_spent DESC"
        )
        result = execute_safe_sql(safe_sql, self.employee_user)
        self.assertIn("LIMIT 50", result["sql"])
        self.assertEqual(result["row_count"], 2)
        self.assertEqual(result["rows"][0]["name"], "Rahul Sharma")

        count_sql = "SELECT COUNT(*) AS total_customers FROM customers_customer"
        count_res = execute_safe_sql(count_sql, self.employee_user)
        self.assertEqual(count_res["rows"][0]["total_customers"], 2)

        unsafe_queries = [
            "DROP TABLE customers_customer",
            "DELETE FROM sales_sale WHERE id = 1",
            "INSERT INTO customers_customer (name, email) VALUES ('x', 'x@x.com')",
            "UPDATE products_product SET unit_price = 1",
            "SELECT * FROM customers_customer",
            "SELECT id, password FROM accounts_user",
            "SELECT name FROM customers_customer; DROP TABLE sales_sale",
            "SELECT name FROM customers_customer -- comment",
            "SELECT name FROM sqlite_master",
            "SELECT id, notes FROM customers_customer",
        ]
        for bad_sql in unsafe_queries:
            with self.assertRaises(SQLValidationError, msg=f"Failed to block: {bad_sql}"):
                validate_sql_query(bad_sql, self.employee_user)

    def test_sql_validator_enforces_admin_only_tables(self):
        admin_table_sql = "SELECT id, action, status FROM activity_logs_activitylog"
        with self.assertRaises(SQLValidationError):
            validate_sql_query(admin_table_sql, self.employee_user)

        validated = validate_sql_query(admin_table_sql, self.admin_user)
        self.assertIn("LIMIT 50", validated)

    def test_business_tools_and_human_approval_integration(self):
        tracker = {"tools_used": [], "structured_data": {}}
        tools = {t.name: t for t in build_business_tools(self.employee_user, tracker)}

        sales_out = tools["sales_analysis"].invoke({"period": "summary"})
        self.assertIn("3500.00", sales_out)

        pending_cust = tools["customer_search"].invoke({"only_pending_payments": True})
        self.assertIn("Rahul Sharma", pending_cust)
        self.assertNotIn("Old Account", pending_cust)

        inactive_cust = tools["customer_search"].invoke({"inactive_days": 60})
        self.assertIn("Old Account", inactive_cust)

        prod_out = tools["product_analysis"].invoke({"only_low_stock": True})
        self.assertIn("AI Ops Pro", prod_out)

        emp_out = tools["employee_performance"].invoke({})
        self.assertIn("Kavya Menon", emp_out)

        report_out = tools["generate_report"].invoke({"report_type": "monthly_sales"})
        self.assertIn("/api/reports/sales/?period=monthly&export=csv", report_out)

        # Creating task via AI tool must submit ApprovalRequest, NOT create Task directly
        task_count_before = Task.objects.count()
        approval_out = tools["create_task_approval"].invoke(
            {
                "title": "Follow up pending invoice",
                "customer_name": "Rahul",
                "priority": "high",
            }
        )
        self.assertIn("pending_approval", approval_out)
        self.assertEqual(Task.objects.count(), task_count_before)
        self.assertEqual(ApprovalRequest.objects.count(), 1)
        self.assertTrue(
            ActivityLog.objects.filter(
                actor_type=ActivityLog.ActorType.AI_AGENT,
                action="ai_proposed_task_approval",
            ).exists()
        )

    def test_langgraph_chat_endpoint_with_tool_calling_and_history(self):
        fake_llm = FakeToolCallingLLM(
            [
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "product_analysis",
                            "args": {"limit": 5},
                            "id": "call_1",
                            "type": "tool_call",
                        }
                    ],
                    usage_metadata={"input_tokens": 50, "output_tokens": 20, "total_tokens": 70},
                ),
                AIMessage(
                    content="AI Ops Pro generated the highest revenue at 3500.00.",
                    usage_metadata={"input_tokens": 80, "output_tokens": 25, "total_tokens": 105},
                ),
            ]
        )

        self.client.force_authenticate(user=self.employee_user)
        with patch(
            "apps.ai_assistant.agent.get_chat_llm",
            return_value=(fake_llm, "gemini", "gemini-2.5-flash"),
        ):
            resp = self.client.post(
                reverse("ai-chat"),
                {"message": "Which product generated the highest revenue?"},
                format="json",
            )

        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("AI Ops Pro", resp.data["reply"])
        self.assertEqual(resp.data["tools_used"][0]["tool"], "product_analysis")
        self.assertEqual(resp.data["token_usage"]["total_tokens"], 175)
        self.assertEqual(AIUsageLog.objects.count(), 1)

        conv_id = resp.data["conversation_id"]
        conv_detail = self.client.get(
            reverse("ai-conversation-detail", kwargs={"pk": conv_id})
        )
        self.assertEqual(conv_detail.status_code, status.HTTP_200_OK)
        self.assertEqual(len(conv_detail.data["messages"]), 2)

        # Another user cannot read someone else's conversation
        self.client.force_authenticate(user=self.admin_user)
        other_resp = self.client.get(
            reverse("ai-conversation-detail", kwargs={"pk": conv_id})
        )
        self.assertEqual(other_resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_sql_assistant_endpoint_executes_valid_and_rejects_unsafe_sql(self):
        self.client.force_authenticate(user=self.employee_user)

        valid_llm = FakeToolCallingLLM(
            [
                AIMessage(
                    content="SELECT name, company FROM customers_customer ORDER BY id ASC LIMIT 5",
                    usage_metadata={"input_tokens": 30, "output_tokens": 15, "total_tokens": 45},
                ),
                AIMessage(
                    content="There are 2 customers returned: Rahul Sharma and Old Account.",
                    usage_metadata={"input_tokens": 40, "output_tokens": 20, "total_tokens": 60},
                ),
            ]
        )
        with patch(
            "apps.ai_assistant.sql_assistant.get_chat_llm",
            return_value=(valid_llm, "gemini", "gemini-2.5-flash"),
        ):
            ok_resp = self.client.post(
                reverse("ai-sql-assistant"),
                {"question": "List our customers"},
                format="json",
            )
        self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(ok_resp.data["row_count"], 2)
        self.assertIn("Rahul Sharma", ok_resp.data["explanation"])

        unsafe_llm = FakeToolCallingLLM(
            [
                AIMessage(content="DROP TABLE customers_customer;"),
            ]
        )
        with patch(
            "apps.ai_assistant.sql_assistant.get_chat_llm",
            return_value=(unsafe_llm, "gemini", "gemini-2.5-flash"),
        ):
            bad_resp = self.client.post(
                reverse("ai-sql-assistant"),
                {"question": "Drop the customers table"},
                format="json",
            )
        self.assertEqual(bad_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(
            ActivityLog.objects.filter(
                action="sql_query_rejected", status=ActivityLog.Status.REJECTED
            ).exists()
        )

    @override_settings(AI_PROVIDER="gemini", GEMINI_API_KEY="")
    def test_missing_api_key_returns_safe_503_error(self):
        self.client.force_authenticate(user=self.employee_user)
        resp = self.client.post(
            reverse("ai-chat"),
            {"message": "Show me total sales"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertIn("GEMINI_API_KEY", resp.data["detail"])
        self.assertEqual(Conversation.objects.count(), 1)
        self.assertEqual(
            AIUsageLog.objects.filter(status=AIUsageLog.Status.FAILED).count(), 1
        )

    @override_settings(
        AI_PROVIDER="gemini",
        GEMINI_API_KEY="test-dummy-key-not-used-online",
        GEMINI_MODEL="gemini-3.5-flash-lite",
    )
    def test_gemini_client_initialization_and_error_classification(self):
        llm, provider, model_name = get_chat_llm()
        self.assertEqual(provider, "gemini")
        self.assertEqual(model_name, "gemini-3.5-flash-lite")
        self.assertEqual(llm.model, "gemini-3.5-flash-lite")

        err_key = classify_llm_error(Exception("401 API_KEY_INVALID"), "gemini", model_name)
        self.assertIsInstance(err_key, LLMConfigurationError)
        self.assertIn("rejected", str(err_key))

        err_model = classify_llm_error(Exception("404 NOT_FOUND"), "gemini", model_name)
        self.assertIsInstance(err_model, LLMConfigurationError)
        self.assertIn("unavailable", str(err_model))

        err_quota = classify_llm_error(Exception("429 RESOURCE_EXHAUSTED"), "gemini", model_name)
        self.assertIsInstance(err_quota, LLMRateLimitError)

        err_timeout = classify_llm_error(TimeoutError("Request timed out"), "gemini", model_name)
        self.assertIsInstance(err_timeout, LLMExecutionError)

    def test_chat_endpoint_surfaces_quota_and_invalid_key_errors_safely(self):
        class FailingLLM:
            def __init__(self, exc):
                self._exc = exc

            def bind_tools(self, tools):
                return self

            def invoke(self, messages):
                raise self._exc

        self.client.force_authenticate(user=self.employee_user)
        with patch(
            "apps.ai_assistant.agent.get_chat_llm",
            return_value=(FailingLLM(Exception("429 RESOURCE_EXHAUSTED")), "gemini", "gemini-3.5-flash-lite"),
        ):
            quota_resp = self.client.post(
                reverse("ai-chat"),
                {"message": "Show me sales"},
                format="json",
            )
        self.assertEqual(quota_resp.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn("quota", quota_resp.data["detail"].lower())

        with patch(
            "apps.ai_assistant.agent.get_chat_llm",
            return_value=(FailingLLM(Exception("401 API_KEY_INVALID")), "gemini", "gemini-3.5-flash-lite"),
        ):
            key_resp = self.client.post(
                reverse("ai-chat"),
                {"message": "Show me sales"},
                format="json",
            )
        self.assertEqual(key_resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertIn("api key", key_resp.data["detail"].lower())

    def test_sql_blocks_unqualified_hidden_columns_ctes_and_dangerous_functions(self):
        blocked_queries = [
            "SELECT user_id FROM employees_employee",
            "SELECT created_by_id FROM sales_sale",
            "SELECT pg_sleep(5) FROM customers_customer",
            "SELECT randomblob(1000000) FROM customers_customer",
            "SELECT sqlite_version() FROM customers_customer",
            "WITH cte AS (SELECT id FROM customers_customer) SELECT id FROM cte",
        ]
        for query in blocked_queries:
            with self.assertRaises(SQLValidationError, msg=f"Failed to block: {query}"):
                validate_sql_query(query, self.admin_user)

    def test_multi_turn_conversation_history_and_prompt_injection_resilience(self):
        seen_message_counts = []

        class HistoryAwareLLM:
            def __init__(self, reply):
                self._reply = reply

            def bind_tools(self, tools):
                return self

            def invoke(self, messages):
                seen_message_counts.append(len(messages))
                return AIMessage(
                    content=self._reply,
                    usage_metadata={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
                )

        self.client.force_authenticate(user=self.employee_user)
        with patch(
            "apps.ai_assistant.agent.get_chat_llm",
            return_value=(HistoryAwareLLM("First reply."), "gemini", "gemini-3.5-flash-lite"),
        ):
            r1 = self.client.post(
                reverse("ai-chat"),
                {"message": "Hello assistant"},
                format="json",
            )
        self.assertEqual(r1.status_code, status.HTTP_200_OK)
        conv_id = r1.data["conversation_id"]

        with patch(
            "apps.ai_assistant.agent.get_chat_llm",
            return_value=(HistoryAwareLLM("Follow-up reply."), "gemini", "gemini-3.5-flash-lite"),
        ):
            r2 = self.client.post(
                reverse("ai-chat"),
                {"message": "Tell me more", "conversation_id": conv_id},
                format="json",
            )
        self.assertEqual(r2.status_code, status.HTTP_200_OK)
        # Turn 1: System + User (2 msgs); Turn 2: System + User1 + Assistant1 + User2 (4 msgs)
        self.assertEqual(seen_message_counts, [2, 4])

        # Verify run_safe_sql rejects prompt-injected SQL even if passed directly
        tracker = {"tools_used": [], "structured_data": {}}
        tools = {t.name: t for t in build_business_tools(self.employee_user, tracker)}
        inj_out = tools["run_safe_sql"].invoke(
            {"sql": "SELECT name FROM customers_customer; DROP TABLE accounts_user;"}
        )
        self.assertIn("SQL rejected", inj_out)
