import json
from decimal import Decimal
from datetime import timedelta
from django.db.models import Count, DecimalField, ExpressionWrapper, F, Max, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from langchain_core.tools import tool
from rest_framework.exceptions import ValidationError

from apps.activity_logs.models import ActivityLog
from apps.activity_logs.services import log_activity
from apps.customers.models import Customer
from apps.employees.models import Employee
from apps.products.models import Product
from apps.reports.services import (
    get_customer_activity_report,
    get_employee_performance_report,
    get_product_performance_report,
    get_sales_report_data,
)
from apps.sales.services import get_sales_summary
from apps.tasks.models import ApprovalRequest
from apps.tasks.services import validate_approval_payload

from .sql_assistant import SQLValidationError, execute_safe_sql


def _record_tool_event(tracker, tool_name, status, summary, data=None):
    tracker["tools_used"].append(
        {
            "tool": tool_name,
            "status": status,
            "summary": summary,
        }
    )
    if data is not None:
        tracker["structured_data"] = data


def build_business_tools(user, tracker):
    """Build LangChain tools bound safely to the authenticated request user."""

    @tool
    def sales_analysis(
        period: str = "summary",
        start_date: str = "",
        end_date: str = "",
    ) -> str:
        """Analyze sales revenue, collected amounts, pending balances, and order counts.
        period can be 'summary', 'daily', 'weekly', or 'monthly'.
        start_date and end_date are optional YYYY-MM-DD strings.
        """
        try:
            start = start_date.strip() or None
            end = end_date.strip() or None
            if period in ("daily", "weekly", "monthly"):
                data = get_sales_report_data(period=period, start_date=start, end_date=end)
                _record_tool_event(
                    tracker,
                    "sales_analysis",
                    "success",
                    f"Retrieved {period} sales breakdown ({len(data['rows'])} periods).",
                    {"type": "table", "headers": data["headers"], "rows": data["rows"][:20]},
                )
                return json.dumps(data)

            summary = get_sales_summary(start_date=start, end_date=end)
            _record_tool_event(
                tracker,
                "sales_analysis",
                "success",
                "Retrieved overall and current-month sales summary.",
                {"type": "summary", "data": summary},
            )
            return json.dumps(summary)
        except Exception as exc:
            _record_tool_event(tracker, "sales_analysis", "error", str(exc))
            return json.dumps({"error": str(exc)})

    @tool
    def customer_search(
        query: str = "",
        only_pending_payments: bool = False,
        inactive_days: int = 0,
        limit: int = 20,
    ) -> str:
        """Search customers, find customers with pending payments, or identify
        customers who have not purchased in the last N days (e.g. inactive_days=60).
        """
        try:
            non_cancelled = ~Q(sales__status="cancelled")
            pending_expr = ExpressionWrapper(
                F("sales__total_amount") - F("sales__paid_amount"),
                output_field=DecimalField(max_digits=12, decimal_places=2),
            )
            qs = Customer.objects.annotate(
                total_purchases=Count("sales", filter=non_cancelled, distinct=True),
                total_spent=Coalesce(
                    Sum("sales__total_amount", filter=non_cancelled),
                    Decimal("0.00"),
                ),
                pending_balance=Coalesce(
                    Sum(pending_expr, filter=non_cancelled),
                    Decimal("0.00"),
                ),
                last_purchase_date=Max("sales__sale_date", filter=non_cancelled),
            )

            if query.strip():
                q_text = query.strip()
                qs = qs.filter(
                    Q(name__icontains=q_text)
                    | Q(email__icontains=q_text)
                    | Q(company__icontains=q_text)
                )

            if only_pending_payments:
                qs = qs.filter(pending_balance__gt=0)

            if inactive_days and inactive_days > 0:
                cutoff = timezone.now() - timedelta(days=int(inactive_days))
                qs = qs.filter(
                    Q(last_purchase_date__isnull=True) | Q(last_purchase_date__lt=cutoff)
                )

            safe_limit = max(1, min(int(limit or 20), 50))
            customers = list(qs.order_by("-pending_balance", "-total_spent")[:safe_limit])
            rows = [
                {
                    "id": c.id,
                    "name": c.name,
                    "company": c.company,
                    "email": c.email,
                    "status": c.status,
                    "total_purchases": c.total_purchases,
                    "total_spent": f"{c.total_spent:.2f}",
                    "pending_balance": f"{c.pending_balance:.2f}",
                    "last_purchase_date": (
                        c.last_purchase_date.strftime("%Y-%m-%d")
                        if c.last_purchase_date
                        else "Never"
                    ),
                }
                for c in customers
            ]
            _record_tool_event(
                tracker,
                "customer_search",
                "success",
                f"Found {len(rows)} matching customer(s).",
                {
                    "type": "table",
                    "headers": [
                        "ID",
                        "Name",
                        "Company",
                        "Orders",
                        "Total Spent",
                        "Pending Balance",
                        "Last Purchase",
                    ],
                    "rows": rows,
                },
            )
            return json.dumps({"count": len(rows), "customers": rows})
        except Exception as exc:
            _record_tool_event(tracker, "customer_search", "error", str(exc))
            return json.dumps({"error": str(exc)})

    @tool
    def product_analysis(
        category: str = "",
        only_low_stock: bool = False,
        limit: int = 20,
    ) -> str:
        """Analyze product revenue, units sold, stock levels, and low-stock items."""
        try:
            non_cancelled = ~Q(sale_items__sale__status="cancelled")
            qs = Product.objects.annotate(
                units_sold=Coalesce(Sum("sale_items__quantity", filter=non_cancelled), 0),
                total_revenue=Coalesce(
                    Sum("sale_items__line_total", filter=non_cancelled),
                    Decimal("0.00"),
                ),
            )

            if category.strip():
                qs = qs.filter(category__iexact=category.strip())
            if only_low_stock:
                qs = qs.filter(stock_quantity__lte=F("low_stock_threshold"))

            safe_limit = max(1, min(int(limit or 20), 50))
            products = list(qs.order_by("-total_revenue", "name")[:safe_limit])
            rows = [
                {
                    "id": p.id,
                    "sku": p.sku,
                    "name": p.name,
                    "category": p.category,
                    "unit_price": f"{p.unit_price:.2f}",
                    "stock_quantity": p.stock_quantity,
                    "is_low_stock": p.is_low_stock,
                    "units_sold": p.units_sold,
                    "total_revenue": f"{p.total_revenue:.2f}",
                }
                for p in products
            ]
            _record_tool_event(
                tracker,
                "product_analysis",
                "success",
                f"Analyzed {len(rows)} product(s).",
                {
                    "type": "table",
                    "headers": [
                        "SKU",
                        "Name",
                        "Category",
                        "Stock",
                        "Units Sold",
                        "Total Revenue",
                    ],
                    "rows": rows,
                },
            )
            return json.dumps({"count": len(rows), "products": rows})
        except Exception as exc:
            _record_tool_event(tracker, "product_analysis", "error", str(exc))
            return json.dumps({"error": str(exc)})

    @tool
    def employee_performance(department: str = "", employee_name: str = "") -> str:
        """Retrieve employee sales counts, revenue generated, target attainment %, and task completion."""
        try:
            report = get_employee_performance_report(
                department=department.strip() or None
            )
            rows = report["rows"]
            if employee_name.strip():
                needle = employee_name.strip().lower()
                rows = [r for r in rows if needle in r["full_name"].lower()]

            _record_tool_event(
                tracker,
                "employee_performance",
                "success",
                f"Retrieved performance for {len(rows)} employee(s).",
                {"type": "table", "headers": report["headers"], "rows": rows},
            )
            return json.dumps({"count": len(rows), "employees": rows})
        except Exception as exc:
            _record_tool_event(tracker, "employee_performance", "error", str(exc))
            return json.dumps({"error": str(exc)})

    @tool
    def generate_report(report_type: str = "monthly_sales") -> str:
        """Generate a structured business report summary and provide CSV/PDF download links.
        report_type must be one of:
        'daily_sales', 'weekly_sales', 'monthly_sales',
        'customer_activity', 'product_performance', 'employee_performance'.
        """
        try:
            mapping = {
                "daily_sales": (
                    lambda: get_sales_report_data(period="daily"),
                    "/api/reports/sales/?period=daily",
                ),
                "weekly_sales": (
                    lambda: get_sales_report_data(period="weekly"),
                    "/api/reports/sales/?period=weekly",
                ),
                "monthly_sales": (
                    lambda: get_sales_report_data(period="monthly"),
                    "/api/reports/sales/?period=monthly",
                ),
                "customer_activity": (
                    lambda: get_customer_activity_report(),
                    "/api/reports/customers/",
                ),
                "product_performance": (
                    lambda: get_product_performance_report(),
                    "/api/reports/products/",
                ),
                "employee_performance": (
                    lambda: get_employee_performance_report(),
                    "/api/reports/employees/",
                ),
            }
            if report_type not in mapping:
                return json.dumps(
                    {
                        "error": (
                            "Invalid report_type. Choose from: "
                            + ", ".join(mapping.keys())
                        )
                    }
                )

            builder, base_endpoint = mapping[report_type]
            report = builder()
            result = {
                "report_type": report["report_type"],
                "summary": report["summary"],
                "headers": report["headers"],
                "rows": report["rows"][:25],
                "csv_download_url": f"{base_endpoint}{'&' if '?' in base_endpoint else '?'}export=csv",
                "pdf_download_url": f"{base_endpoint}{'&' if '?' in base_endpoint else '?'}export=pdf",
            }
            log_activity(
                user=user,
                actor_type=ActivityLog.ActorType.AI_AGENT,
                action="ai_generated_report",
                target_type="report",
                target_id=report["report_type"],
                details={"row_count": len(report["rows"])},
            )
            _record_tool_event(
                tracker,
                "generate_report",
                "success",
                f"Generated {report['report_type']}.",
                {
                    "type": "report",
                    "headers": result["headers"],
                    "rows": result["rows"],
                    "csv_download_url": result["csv_download_url"],
                    "pdf_download_url": result["pdf_download_url"],
                },
            )
            return json.dumps(result)
        except Exception as exc:
            _record_tool_event(tracker, "generate_report", "error", str(exc))
            return json.dumps({"error": str(exc)})

    @tool
    def create_task_approval(
        title: str,
        description: str = "",
        customer_name: str = "",
        assigned_to_name: str = "",
        priority: str = "medium",
        due_date: str = "",
    ) -> str:
        """Propose creating a business task. This submits a Human Approval Request
        instead of creating the task immediately, so an admin can review and approve it.
        """
        try:
            payload = {
                "title": title.strip(),
                "description": description.strip(),
                "priority": priority.strip().lower() or "medium",
            }
            if due_date.strip():
                payload["due_date"] = due_date.strip()

            if customer_name.strip():
                matches = list(
                    Customer.objects.filter(name__icontains=customer_name.strip())[:5]
                )
                if not matches:
                    return json.dumps(
                        {
                            "needs_clarification": True,
                            "error": f"No customer found matching '{customer_name}'. Ask the user to clarify the customer name.",
                        }
                    )
                if len(matches) > 1:
                    names = [f"{c.name} (ID {c.id})" for c in matches]
                    return json.dumps(
                        {
                            "needs_clarification": True,
                            "error": f"Multiple customers match '{customer_name}': {', '.join(names)}. Ask the user which one.",
                        }
                    )
                payload["customer_id"] = matches[0].id

            if assigned_to_name.strip():
                emp_matches = list(
                    Employee.objects.filter(full_name__icontains=assigned_to_name.strip())[:5]
                )
                if not emp_matches:
                    return json.dumps(
                        {
                            "needs_clarification": True,
                            "error": f"No employee found matching '{assigned_to_name}'.",
                        }
                    )
                if len(emp_matches) > 1:
                    names = [f"{e.full_name} (ID {e.id})" for e in emp_matches]
                    return json.dumps(
                        {
                            "needs_clarification": True,
                            "error": f"Multiple employees match '{assigned_to_name}': {', '.join(names)}.",
                        }
                    )
                payload["assigned_to_id"] = emp_matches[0].id

            validate_approval_payload(ApprovalRequest.ActionType.CREATE_TASK, payload)
            approval = ApprovalRequest.objects.create(
                action_type=ApprovalRequest.ActionType.CREATE_TASK,
                title=f"Create Task: {payload['title']}",
                description=description.strip() or f"AI-proposed task: {payload['title']}",
                payload=payload,
                requested_by=user,
            )
            log_activity(
                user=user,
                actor_type=ActivityLog.ActorType.AI_AGENT,
                action="ai_proposed_task_approval",
                target_type="approval_request",
                target_id=approval.id,
                details={"payload": payload},
            )
            result = {
                "status": "pending_approval",
                "approval_request_id": approval.id,
                "action_type": approval.action_type,
                "title": approval.title,
                "payload": payload,
                "message": "Task creation requires human admin approval before execution.",
            }
            _record_tool_event(
                tracker,
                "create_task_approval",
                "pending_approval",
                f"Submitted approval request #{approval.id} for task creation.",
                {"type": "approval_request", "approval": result},
            )
            return json.dumps(result)
        except ValidationError as exc:
            _record_tool_event(tracker, "create_task_approval", "error", str(exc))
            return json.dumps({"error": str(exc)})
        except Exception as exc:
            _record_tool_event(tracker, "create_task_approval", "error", str(exc))
            return json.dumps({"error": str(exc)})

    @tool
    def send_notification_approval(
        title: str,
        message: str,
        recipient_username: str = "",
    ) -> str:
        """Propose sending a notification to a user. Submits a Human Approval Request
        so an admin can approve before the notification is sent.
        """
        try:
            payload = {"title": title.strip(), "message": message.strip()}
            if recipient_username.strip():
                from django.contrib.auth import get_user_model

                UserModel = get_user_model()
                recipient = UserModel.objects.filter(
                    username__iexact=recipient_username.strip(), is_active=True
                ).first()
                if not recipient:
                    return json.dumps(
                        {
                            "needs_clarification": True,
                            "error": f"No active user found with username '{recipient_username}'.",
                        }
                    )
                payload["recipient_user_id"] = recipient.id

            validate_approval_payload(ApprovalRequest.ActionType.SEND_NOTIFICATION, payload)
            approval = ApprovalRequest.objects.create(
                action_type=ApprovalRequest.ActionType.SEND_NOTIFICATION,
                title=f"Send Notification: {payload['title']}",
                description=payload["message"],
                payload=payload,
                requested_by=user,
            )
            log_activity(
                user=user,
                actor_type=ActivityLog.ActorType.AI_AGENT,
                action="ai_proposed_notification_approval",
                target_type="approval_request",
                target_id=approval.id,
                details={"payload": payload},
            )
            result = {
                "status": "pending_approval",
                "approval_request_id": approval.id,
                "action_type": approval.action_type,
                "title": approval.title,
                "message": "Notification requires human admin approval before sending.",
            }
            _record_tool_event(
                tracker,
                "send_notification_approval",
                "pending_approval",
                f"Submitted approval request #{approval.id} for notification.",
                {"type": "approval_request", "approval": result},
            )
            return json.dumps(result)
        except Exception as exc:
            _record_tool_event(tracker, "send_notification_approval", "error", str(exc))
            return json.dumps({"error": str(exc)})

    @tool
    def run_safe_sql(sql: str) -> str:
        """Execute a validated read-only SQL SELECT query against approved business tables
        when specialized tools cannot answer a custom analytical question.
        """
        try:
            result = execute_safe_sql(sql, user)
            _record_tool_event(
                tracker,
                "run_safe_sql",
                "success",
                f"Executed read-only SQL query ({result['row_count']} rows).",
                {
                    "type": "table",
                    "headers": result["columns"],
                    "rows": result["rows"][:25],
                    "sql": result["sql"],
                },
            )
            return json.dumps(result)
        except SQLValidationError as exc:
            _record_tool_event(tracker, "run_safe_sql", "rejected", str(exc))
            return json.dumps({"error": f"SQL rejected: {exc}"})
        except Exception as exc:
            _record_tool_event(tracker, "run_safe_sql", "error", str(exc))
            return json.dumps({"error": str(exc)})

    return [
        sales_analysis,
        customer_search,
        product_analysis,
        employee_performance,
        generate_report,
        create_task_approval,
        send_notification_approval,
        run_safe_sql,
    ]
