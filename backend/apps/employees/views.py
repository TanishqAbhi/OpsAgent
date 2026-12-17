from decimal import Decimal
from django.db.models import Avg, Count, Q, Sum
from django.db.models.functions import Coalesce
from rest_framework import filters, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsAdminRole, IsEmployeeOrAdmin

from .models import Employee
from .serializers import EmployeeSerializer


class EmployeeViewSet(viewsets.ModelViewSet):
    serializer_class = EmployeeSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["employee_code", "full_name", "email", "department", "position"]
    ordering_fields = ["full_name", "hire_date", "monthly_sales_target", "created_at"]
    ordering = ["full_name"]

    def get_permissions(self):
        if self.action in ("list", "retrieve", "performance"):
            return [IsEmployeeOrAdmin()]
        return [IsAdminRole()]

    def get_queryset(self):
        queryset = Employee.objects.select_related("user").annotate(
            total_sales_count=Count(
                "sales",
                filter=Q(sales__status="completed"),
                distinct=True,
            ),
            total_revenue=Coalesce(
                Sum("sales__total_amount", filter=Q(sales__status="completed")),
                Decimal("0.00"),
            ),
        )

        status_param = self.request.query_params.get("status")
        if status_param:
            queryset = queryset.filter(status=status_param)

        department_param = self.request.query_params.get("department")
        if department_param:
            queryset = queryset.filter(department__iexact=department_param.strip())

        return queryset

    @action(detail=True, methods=["get"])
    def performance(self, request, pk=None):
        employee = self.get_object()
        completed_sales = employee.sales.filter(status="completed")
        metrics = completed_sales.aggregate(
            total_sales=Count("id"),
            total_revenue=Coalesce(Sum("total_amount"), Decimal("0.00")),
            average_sale_value=Coalesce(Avg("total_amount"), Decimal("0.00")),
        )

        target = employee.monthly_sales_target
        attainment_percent = 0.0
        if target > 0:
            attainment_percent = round(
                float(metrics["total_revenue"] / target * 100), 2
            )

        return Response(
            {
                "employee_id": employee.id,
                "employee_code": employee.employee_code,
                "full_name": employee.full_name,
                "department": employee.department,
                "position": employee.position,
                "monthly_sales_target": str(target),
                "total_sales": metrics["total_sales"],
                "total_revenue": f"{metrics['total_revenue']:.2f}",
                "average_sale_value": f"{metrics['average_sale_value']:.2f}",
                "target_attainment_percent": attainment_percent,
            }
        )
