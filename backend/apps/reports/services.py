from decimal import Decimal
from datetime import timedelta
from django.db.models import Count, DecimalField, ExpressionWrapper, F, Max, Q, Sum
from django.db.models.functions import Coalesce, TruncDay, TruncMonth, TruncWeek
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.customers.models import Customer
from apps.employees.models import Employee
from apps.products.models import Product
from apps.sales.models import Sale
from apps.tasks.models import Task


def get_sales_report_data(period="monthly", start_date=None, end_date=None):
    trunc_map = {
        "daily": TruncDay("sale_date"),
        "weekly": TruncWeek("sale_date"),
        "monthly": TruncMonth("sale_date"),
    }
    if period not in trunc_map:
        raise ValidationError({"period": "Period must be 'daily', 'weekly', or 'monthly'."})

    queryset = Sale.objects.exclude(status=Sale.Status.CANCELLED)
    if start_date:
        queryset = queryset.filter(sale_date__date__gte=start_date)
    if end_date:
        queryset = queryset.filter(sale_date__date__lte=end_date)

    pending_expr = ExpressionWrapper(
        F("total_amount") - F("paid_amount"),
        output_field=DecimalField(max_digits=12, decimal_places=2),
    )

    grouped = (
        queryset.annotate(bucket=trunc_map[period])
        .values("bucket")
        .annotate(
            orders_count=Count("id"),
            total_revenue=Coalesce(Sum("total_amount"), Decimal("0.00")),
            total_collected=Coalesce(Sum("paid_amount"), Decimal("0.00")),
            pending_amount=Coalesce(Sum(pending_expr), Decimal("0.00")),
        )
        .order_by("bucket")
    )

    rows = []
    for item in grouped:
        bucket_dt = item["bucket"]
        if period == "monthly":
            label = bucket_dt.strftime("%Y-%m")
        else:
            label = bucket_dt.strftime("%Y-%m-%d")
        rows.append(
            {
                "period": label,
                "orders_count": item["orders_count"],
                "total_revenue": f"{item['total_revenue']:.2f}",
                "total_collected": f"{item['total_collected']:.2f}",
                "pending_amount": f"{item['pending_amount']:.2f}",
            }
        )

    totals = queryset.aggregate(
        total_orders=Count("id"),
        total_revenue=Coalesce(Sum("total_amount"), Decimal("0.00")),
        total_collected=Coalesce(Sum("paid_amount"), Decimal("0.00")),
        total_pending=Coalesce(Sum(pending_expr), Decimal("0.00")),
    )

    return {
        "report_type": f"{period}_sales_report",
        "period": period,
        "summary": {
            "total_orders": totals["total_orders"],
            "total_revenue": f"{totals['total_revenue']:.2f}",
            "total_collected": f"{totals['total_collected']:.2f}",
            "total_pending": f"{totals['total_pending']:.2f}",
        },
        "headers": ["Period", "Orders", "Total Revenue", "Collected", "Pending"],
        "rows": rows,
    }


def get_customer_activity_report(inactive_days=None):
    non_cancelled = ~Q(sales__status="cancelled")
    pending_expr = ExpressionWrapper(
        F("sales__total_amount") - F("sales__paid_amount"),
        output_field=DecimalField(max_digits=12, decimal_places=2),
    )

    queryset = Customer.objects.annotate(
        total_orders=Count("sales", filter=non_cancelled, distinct=True),
        total_spent=Coalesce(
            Sum("sales__total_amount", filter=non_cancelled),
            Decimal("0.00"),
        ),
        pending_balance=Coalesce(
            Sum(pending_expr, filter=non_cancelled),
            Decimal("0.00"),
        ),
        last_purchase_date=Max("sales__sale_date", filter=non_cancelled),
    ).order_by("-total_spent", "name")

    if inactive_days is not None:
        cutoff = timezone.now() - timedelta(days=inactive_days)
        queryset = queryset.filter(
            Q(last_purchase_date__isnull=True) | Q(last_purchase_date__lt=cutoff)
        )

    rows = []
    for customer in queryset:
        rows.append(
            {
                "customer_id": customer.id,
                "name": customer.name,
                "company": customer.company,
                "status": customer.status,
                "total_orders": customer.total_orders,
                "total_spent": f"{customer.total_spent:.2f}",
                "pending_balance": f"{customer.pending_balance:.2f}",
                "last_purchase_date": (
                    customer.last_purchase_date.strftime("%Y-%m-%d")
                    if customer.last_purchase_date
                    else "Never"
                ),
            }
        )

    return {
        "report_type": "customer_activity_report",
        "summary": {"total_customers": len(rows)},
        "headers": [
            "ID",
            "Name",
            "Company",
            "Status",
            "Orders",
            "Total Spent",
            "Pending Balance",
            "Last Purchase",
        ],
        "rows": rows,
    }


def get_product_performance_report(category=None):
    non_cancelled = ~Q(sale_items__sale__status="cancelled")
    queryset = Product.objects.annotate(
        units_sold=Coalesce(Sum("sale_items__quantity", filter=non_cancelled), 0),
        total_revenue=Coalesce(
            Sum("sale_items__line_total", filter=non_cancelled),
            Decimal("0.00"),
        ),
    ).order_by("-total_revenue", "name")

    if category:
        queryset = queryset.filter(category__iexact=category.strip())

    rows = []
    for product in queryset:
        profit = product.total_revenue - (product.cost_price * product.units_sold)
        rows.append(
            {
                "sku": product.sku,
                "name": product.name,
                "category": product.category,
                "unit_price": f"{product.unit_price:.2f}",
                "stock_quantity": product.stock_quantity,
                "units_sold": product.units_sold,
                "total_revenue": f"{product.total_revenue:.2f}",
                "estimated_profit": f"{profit:.2f}",
            }
        )

    return {
        "report_type": "product_performance_report",
        "summary": {"total_products": len(rows)},
        "headers": [
            "SKU",
            "Product",
            "Category",
            "Unit Price",
            "Stock",
            "Units Sold",
            "Total Revenue",
            "Est. Profit",
        ],
        "rows": rows,
    }


def get_employee_performance_report(department=None):
    # Query sales and tasks separately to avoid multiplicative join counts.
    employees = Employee.objects.all().order_by("full_name")
    if department:
        employees = employees.filter(department__iexact=department.strip())

    sales_by_emp = {
        row["employee_id"]: row
        for row in Sale.objects.filter(
            status=Sale.Status.COMPLETED,
            employee_id__isnull=False,
        )
        .values("employee_id")
        .annotate(
            total_sales=Count("id"),
            total_revenue=Coalesce(Sum("total_amount"), Decimal("0.00")),
        )
    }

    tasks_by_emp = {
        row["assigned_to_id"]: row
        for row in Task.objects.filter(assigned_to_id__isnull=False)
        .values("assigned_to_id")
        .annotate(
            total_tasks=Count("id"),
            completed_tasks=Count("id", filter=Q(status=Task.Status.COMPLETED)),
            pending_tasks=Count(
                "id", filter=Q(status__in=[Task.Status.PENDING, Task.Status.IN_PROGRESS])
            ),
        )
    }

    rows = []
    for emp in employees:
        sale_stats = sales_by_emp.get(emp.id, {})
        task_stats = tasks_by_emp.get(emp.id, {})
        revenue = sale_stats.get("total_revenue", Decimal("0.00"))
        target = emp.monthly_sales_target
        attainment = (
            round(float(revenue / target * 100), 2) if target > 0 else 0.0
        )

        rows.append(
            {
                "employee_code": emp.employee_code,
                "full_name": emp.full_name,
                "department": emp.department,
                "total_sales": sale_stats.get("total_sales", 0),
                "total_revenue": f"{revenue:.2f}",
                "target_attainment_percent": attainment,
                "completed_tasks": task_stats.get("completed_tasks", 0),
                "pending_tasks": task_stats.get("pending_tasks", 0),
            }
        )

    return {
        "report_type": "employee_performance_report",
        "summary": {"total_employees": len(rows)},
        "headers": [
            "Code",
            "Employee",
            "Department",
            "Sales",
            "Revenue",
            "Target %",
            "Completed Tasks",
            "Open Tasks",
        ],
        "rows": rows,
    }
