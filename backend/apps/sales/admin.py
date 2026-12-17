from django.contrib import admin

from .models import Sale, SaleItem


class SaleItemInline(admin.TabularInline):
    model = SaleItem
    extra = 0
    readonly_fields = ("line_total",)


@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = (
        "invoice_number",
        "customer",
        "employee",
        "total_amount",
        "paid_amount",
        "payment_status",
        "status",
        "sale_date",
    )
    list_filter = ("status", "payment_status")
    search_fields = ("invoice_number", "customer__name")
    inlines = [SaleItemInline]
