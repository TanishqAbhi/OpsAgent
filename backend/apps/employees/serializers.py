from decimal import Decimal
from rest_framework import serializers

from .models import Employee


class EmployeeSerializer(serializers.ModelSerializer):
    total_sales_count = serializers.IntegerField(read_only=True, default=0)
    total_revenue = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        read_only=True,
        default=Decimal("0.00"),
    )
    username = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = Employee
        fields = [
            "id",
            "user",
            "username",
            "employee_code",
            "full_name",
            "email",
            "phone",
            "department",
            "position",
            "status",
            "hire_date",
            "monthly_sales_target",
            "total_sales_count",
            "total_revenue",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_email(self, value):
        normalized = value.strip().lower()
        qs = Employee.objects.filter(email__iexact=normalized)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("An employee with this email already exists.")
        return normalized

    def validate_employee_code(self, value):
        normalized = value.strip().upper()
        qs = Employee.objects.filter(employee_code__iexact=normalized)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("This employee code is already in use.")
        return normalized
