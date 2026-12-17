from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsEmployeeOrAdmin
from apps.activity_logs.services import log_activity

from .exporters import build_csv_response, build_pdf_response
from .services import (
    get_customer_activity_report,
    get_employee_performance_report,
    get_product_performance_report,
    get_sales_report_data,
)


def _format_report_response(request, report_data, title, filename_prefix, row_keys):
    export_format = request.query_params.get("export", "json").lower()
    if export_format not in ("json", "csv", "pdf"):
        raise ValidationError({"export": "Export format must be 'json', 'csv', or 'pdf'."})

    if export_format == "json":
        return Response(report_data)

    row_values = [[row[key] for key in row_keys] for row in report_data["rows"]]
    log_activity(
        user=request.user,
        action=f"report_exported_{export_format}",
        target_type="report",
        target_id=report_data["report_type"],
        details={"format": export_format, "row_count": len(row_values)},
    )

    if export_format == "csv":
        return build_csv_response(
            filename=f"{filename_prefix}.csv",
            headers=report_data["headers"],
            row_values=row_values,
        )

    return build_pdf_response(
        filename=f"{filename_prefix}.pdf",
        title=title,
        headers=report_data["headers"],
        row_values=row_values,
        summary=report_data.get("summary"),
    )


class SalesReportView(APIView):
    permission_classes = [IsEmployeeOrAdmin]

    def get(self, request):
        period = request.query_params.get("period", "monthly").lower()
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")
        data = get_sales_report_data(
            period=period,
            start_date=start_date,
            end_date=end_date,
        )
        return _format_report_response(
            request=request,
            report_data=data,
            title=f"{period.title()} Sales Report",
            filename_prefix=f"sales_{period}_report",
            row_keys=[
                "period",
                "orders_count",
                "total_revenue",
                "total_collected",
                "pending_amount",
            ],
        )


class CustomerActivityReportView(APIView):
    permission_classes = [IsEmployeeOrAdmin]

    def get(self, request):
        inactive_param = request.query_params.get("inactive_days")
        inactive_days = int(inactive_param) if inactive_param and inactive_param.isdigit() else None
        data = get_customer_activity_report(inactive_days=inactive_days)
        return _format_report_response(
            request=request,
            report_data=data,
            title="Customer Activity Report",
            filename_prefix="customer_activity_report",
            row_keys=[
                "customer_id",
                "name",
                "company",
                "status",
                "total_orders",
                "total_spent",
                "pending_balance",
                "last_purchase_date",
            ],
        )


class ProductPerformanceReportView(APIView):
    permission_classes = [IsEmployeeOrAdmin]

    def get(self, request):
        category = request.query_params.get("category")
        data = get_product_performance_report(category=category)
        return _format_report_response(
            request=request,
            report_data=data,
            title="Product Performance Report",
            filename_prefix="product_performance_report",
            row_keys=[
                "sku",
                "name",
                "category",
                "unit_price",
                "stock_quantity",
                "units_sold",
                "total_revenue",
                "estimated_profit",
            ],
        )


class EmployeePerformanceReportView(APIView):
    permission_classes = [IsEmployeeOrAdmin]

    def get(self, request):
        department = request.query_params.get("department")
        data = get_employee_performance_report(department=department)
        return _format_report_response(
            request=request,
            report_data=data,
            title="Employee Performance Report",
            filename_prefix="employee_performance_report",
            row_keys=[
                "employee_code",
                "full_name",
                "department",
                "total_sales",
                "total_revenue",
                "target_attainment_percent",
                "completed_tasks",
                "pending_tasks",
            ],
        )
