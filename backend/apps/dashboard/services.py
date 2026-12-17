from datetime import timedelta
from decimal import Decimal
from django.db.models import Count, DecimalField, ExpressionWrapper, F, Q, Sum
from django.db.models.functions import Coalesce, TruncDay, TruncMonth
from django.utils import timezone

from apps.activity_logs.models import ActivityLog
from apps.customers.models import Customer
from apps.employees.models import Employee
from apps.products.models import Product
from apps.sales.models import Sale, SaleItem
from apps.tasks.models import ApprovalRequest, Task


def get_dashboard_overview(user):
    now = timezone.now()
    non_cancelled_sales = Sale.objects.exclude(status=Sale.Status.CANCELLED)

    pending_expr = ExpressionWrapper(
        F("total_amount") - F("paid_amount"),
        output_field=DecimalField(max_digits=12, decimal_places=2),
    )

    sales_stats = non_cancelled_sales.aggregate(
        total_sales=Count("id"),
        total_revenue=Coalesce(Sum("total_amount"), Decimal("0.00")),
        total_collected=Coalesce(Sum("paid_amount"), Decimal("0.00")),
        total_pending_payments=Coalesce(Sum(pending_expr), Decimal("0.00")),
    )

    month_stats = non_cancelled_sales.filter(
        sale_date__year=now.year,
        sale_date__month=now.month,
    ).aggregate(
        current_month_sales=Count("id"),
        current_month_revenue=Coalesce(Sum("total_amount"), Decimal("0.00")),
    )

    customers_with_pending = (
        non_cancelled_sales.filter(total_amount__gt=F("paid_amount"))
        .values("customer_id")
        .distinct()
        .count()
    )

    customer_stats = Customer.objects.aggregate(
        total_customers=Count("id"),
        active_customers=Count("id", filter=Q(status=Customer.Status.ACTIVE)),
    )

    product_stats = Product.objects.aggregate(
        total_products=Count("id"),
        low_stock_products_count=Count(
            "id",
            filter=Q(is_active=True, stock_quantity__lte=F("low_stock_threshold")),
        ),
    )

    employee_stats = Employee.objects.aggregate(
        total_employees=Count("id"),
        active_employees=Count("id", filter=Q(status=Employee.Status.ACTIVE)),
    )

    task_stats = Task.objects.aggregate(
        pending_tasks=Count("id", filter=Q(status=Task.Status.PENDING)),
        in_progress_tasks=Count("id", filter=Q(status=Task.Status.IN_PROGRESS)),
        completed_tasks=Count("id", filter=Q(status=Task.Status.COMPLETED)),
    )

    pending_approvals = ApprovalRequest.objects.filter(
        status=ApprovalRequest.Status.PENDING
    ).count()

    # Monthly revenue trend (last 12 months)
    year_ago = now - timedelta(days=365)
    monthly_rows = (
        non_cancelled_sales.filter(sale_date__gte=year_ago)
        .annotate(month=TruncMonth("sale_date"))
        .values("month")
        .annotate(
            revenue=Coalesce(Sum("total_amount"), Decimal("0.00")),
            orders=Count("id"),
        )
        .order_by("month")
    )
    monthly_revenue_chart = [
        {
            "month": row["month"].strftime("%Y-%m"),
            "revenue": float(row["revenue"]),
            "orders": row["orders"],
        }
        for row in monthly_rows
    ]

    # Daily sales performance (last 14 days)
    two_weeks_ago = now - timedelta(days=14)
    daily_rows = (
        non_cancelled_sales.filter(sale_date__gte=two_weeks_ago)
        .annotate(day=TruncDay("sale_date"))
        .values("day")
        .annotate(
            revenue=Coalesce(Sum("total_amount"), Decimal("0.00")),
            orders=Count("id"),
        )
        .order_by("day")
    )
    sales_performance_chart = [
        {
            "date": row["day"].strftime("%Y-%m-%d"),
            "revenue": float(row["revenue"]),
            "orders": row["orders"],
        }
        for row in daily_rows
    ]

    # Top 5 performing products
    top_products_qs = (
        SaleItem.objects.exclude(sale__status=Sale.Status.CANCELLED)
        .values("product_id", "product__sku", "product__name")
        .annotate(
            units_sold=Coalesce(Sum("quantity"), 0),
            total_revenue=Coalesce(Sum("line_total"), Decimal("0.00")),
        )
        .order_by("-total_revenue")[:5]
    )
    top_products = [
        {
            "product_id": row["product_id"],
            "sku": row["product__sku"],
            "name": row["product__name"],
            "units_sold": row["units_sold"],
            "total_revenue": f"{row['total_revenue']:.2f}",
        }
        for row in top_products_qs
    ]

    low_stock_products = list(
        Product.objects.filter(
            is_active=True,
            stock_quantity__lte=F("low_stock_threshold"),
        )
        .order_by("stock_quantity")
        .values("id", "sku", "name", "stock_quantity", "low_stock_threshold")[:10]
    )

    recent_transactions = [
        {
            "id": sale.id,
            "invoice_number": sale.invoice_number,
            "customer_name": sale.customer.name,
            "total_amount": f"{sale.total_amount:.2f}",
            "paid_amount": f"{sale.paid_amount:.2f}",
            "payment_status": sale.payment_status,
            "status": sale.status,
            "sale_date": sale.sale_date,
        }
        for sale in non_cancelled_sales.select_related("customer").order_by("-sale_date")[:8]
    ]

    activity_qs = ActivityLog.objects.select_related("user")
    if not user.is_admin_role:
        activity_qs = activity_qs.filter(user=user)

    recent_activities = [
        {
            "id": log.id,
            "username": log.user.username if log.user else None,
            "actor_type": log.actor_type,
            "action": log.action,
            "target_type": log.target_type,
            "target_id": log.target_id,
            "status": log.status,
            "created_at": log.created_at,
        }
        for log in activity_qs[:10]
    ]

    return {
        "summary": {
            "total_revenue": f"{sales_stats['total_revenue']:.2f}",
            "total_collected": f"{sales_stats['total_collected']:.2f}",
            "total_pending_payments": f"{sales_stats['total_pending_payments']:.2f}",
            "customers_with_pending_payments": customers_with_pending,
            "total_sales": sales_stats["total_sales"],
            "current_month_sales": month_stats["current_month_sales"],
            "current_month_revenue": f"{month_stats['current_month_revenue']:.2f}",
            "total_customers": customer_stats["total_customers"],
            "active_customers": customer_stats["active_customers"],
            "total_products": product_stats["total_products"],
            "low_stock_products_count": product_stats["low_stock_products_count"],
            "total_employees": employee_stats["total_employees"],
            "active_employees": employee_stats["active_employees"],
            "pending_tasks": task_stats["pending_tasks"],
            "in_progress_tasks": task_stats["in_progress_tasks"],
            "completed_tasks": task_stats["completed_tasks"],
            "pending_approvals": pending_approvals,
        },
        "monthly_revenue_chart": monthly_revenue_chart,
        "sales_performance_chart": sales_performance_chart,
        "top_products": top_products,
        "low_stock_products": low_stock_products,
        "recent_transactions": recent_transactions,
        "recent_activities": recent_activities,
    }
