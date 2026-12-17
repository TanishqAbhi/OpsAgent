from django.contrib import admin

from .models import Employee


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = (
        "employee_code",
        "full_name",
        "department",
        "position",
        "status",
        "monthly_sales_target",
    )
    list_filter = ("status", "department")
    search_fields = ("employee_code", "full_name", "email", "department")
