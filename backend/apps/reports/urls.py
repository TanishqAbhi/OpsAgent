from django.urls import path

from .views import (
    CustomerActivityReportView,
    EmployeePerformanceReportView,
    ProductPerformanceReportView,
    SalesReportView,
)

urlpatterns = [
    path("sales/", SalesReportView.as_view(), name="report-sales"),
    path("customers/", CustomerActivityReportView.as_view(), name="report-customers"),
    path("products/", ProductPerformanceReportView.as_view(), name="report-products"),
    path("employees/", EmployeePerformanceReportView.as_view(), name="report-employees"),
]
