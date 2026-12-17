import uuid
from decimal import Decimal
from django.db import transaction
from django.db.models import Count, DecimalField, ExpressionWrapper, F, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.products.models import Product

from .models import Sale, SaleItem


def generate_invoice_number():
    date_part = timezone.now().strftime("%Y%m%d")
    random_part = uuid.uuid4().hex[:6].upper()
    return f"INV-{date_part}-{random_part}"


def compute_payment_status(total_amount, paid_amount):
    if paid_amount <= Decimal("0.00"):
        return Sale.PaymentStatus.PENDING
    if paid_amount >= total_amount:
        return Sale.PaymentStatus.PAID
    return Sale.PaymentStatus.PARTIAL


@transaction.atomic
def create_sale(validated_data, user):
    items_data = validated_data.pop("items", [])
    if not items_data:
        raise ValidationError({"items": "At least one product item is required."})

    status_value = validated_data.get("status", Sale.Status.COMPLETED)
    paid_amount = validated_data.get("paid_amount", Decimal("0.00"))
    invoice_number = validated_data.get("invoice_number") or generate_invoice_number()

    product_ids = sorted({item["product"].id for item in items_data})
    locked_products = {
        product.id: product
        for product in Product.objects.select_for_update().filter(id__in=product_ids)
    }

    # Aggregate requested quantities per product so duplicate line items cannot bypass stock checks.
    requested_by_product = {}
    for item in items_data:
        pid = item["product"].id
        requested_by_product[pid] = requested_by_product.get(pid, 0) + item["quantity"]

    for pid, total_qty in requested_by_product.items():
        product = locked_products.get(pid)
        if not product or not product.is_active:
            raise ValidationError(
                {"items": f"Product ID {pid} is inactive or unavailable."}
            )
        if status_value != Sale.Status.CANCELLED and product.stock_quantity < total_qty:
            raise ValidationError(
                {
                    "items": (
                        f"Insufficient stock for '{product.name}'. "
                        f"Available: {product.stock_quantity}, requested: {total_qty}."
                    )
                }
            )

    total_amount = Decimal("0.00")
    prepared_items = []
    for item in items_data:
        product = locked_products[item["product"].id]
        unit_price = item.get("unit_price") or product.unit_price
        quantity = item["quantity"]
        line_total = (unit_price * quantity).quantize(Decimal("0.01"))
        total_amount += line_total
        prepared_items.append(
            {
                "product": product,
                "quantity": quantity,
                "unit_price": unit_price,
                "line_total": line_total,
            }
        )

    if paid_amount < Decimal("0.00") or paid_amount > total_amount:
        raise ValidationError(
            {
                "paid_amount": (
                    f"Paid amount must be between 0.00 and {total_amount:.2f}."
                )
            }
        )

    payment_status = compute_payment_status(total_amount, paid_amount)

    sale = Sale.objects.create(
        invoice_number=invoice_number,
        customer=validated_data["customer"],
        employee=validated_data.get("employee"),
        sale_date=validated_data.get("sale_date") or timezone.now(),
        status=status_value,
        payment_status=payment_status,
        total_amount=total_amount,
        paid_amount=paid_amount,
        notes=validated_data.get("notes", ""),
        created_by=user,
    )

    SaleItem.objects.bulk_create(
        [
            SaleItem(
                sale=sale,
                product=entry["product"],
                quantity=entry["quantity"],
                unit_price=entry["unit_price"],
                line_total=entry["line_total"],
            )
            for entry in prepared_items
        ]
    )

    if status_value != Sale.Status.CANCELLED:
        for pid, total_qty in requested_by_product.items():
            product = locked_products[pid]
            product.stock_quantity -= total_qty
            product.save(update_fields=["stock_quantity", "updated_at"])

    return sale


@transaction.atomic
def record_sale_payment(sale, amount):
    if sale.status == Sale.Status.CANCELLED:
        raise ValidationError({"detail": "Cannot record payment for a cancelled sale."})

    if amount <= Decimal("0.00"):
        raise ValidationError({"amount": "Payment amount must be greater than zero."})

    new_paid = (sale.paid_amount + amount).quantize(Decimal("0.01"))
    if new_paid > sale.total_amount:
        raise ValidationError(
            {
                "amount": (
                    f"Payment exceeds remaining balance of {sale.pending_amount:.2f}."
                )
            }
        )

    sale.paid_amount = new_paid
    sale.payment_status = compute_payment_status(sale.total_amount, new_paid)
    sale.save(update_fields=["paid_amount", "payment_status", "updated_at"])
    return sale


@transaction.atomic
def cancel_sale(sale):
    if sale.status == Sale.Status.CANCELLED:
        raise ValidationError({"detail": "This sale is already cancelled."})

    items = list(sale.items.select_related("product"))
    product_ids = sorted({item.product_id for item in items})
    locked_products = {
        product.id: product
        for product in Product.objects.select_for_update().filter(id__in=product_ids)
    }

    for item in items:
        product = locked_products[item.product_id]
        product.stock_quantity += item.quantity
        product.save(update_fields=["stock_quantity", "updated_at"])

    sale.status = Sale.Status.CANCELLED
    sale.save(update_fields=["status", "updated_at"])
    return sale


def get_sales_summary(start_date=None, end_date=None):
    queryset = Sale.objects.exclude(status=Sale.Status.CANCELLED)
    if start_date:
        queryset = queryset.filter(sale_date__date__gte=start_date)
    if end_date:
        queryset = queryset.filter(sale_date__date__lte=end_date)

    pending_expr = ExpressionWrapper(
        F("total_amount") - F("paid_amount"),
        output_field=DecimalField(max_digits=12, decimal_places=2),
    )

    totals = queryset.aggregate(
        total_orders=Count("id"),
        total_revenue=Coalesce(Sum("total_amount"), Decimal("0.00")),
        total_collected=Coalesce(Sum("paid_amount"), Decimal("0.00")),
        total_pending=Coalesce(Sum(pending_expr), Decimal("0.00")),
    )

    now = timezone.now()
    month_totals = Sale.objects.filter(
        sale_date__year=now.year,
        sale_date__month=now.month,
    ).exclude(status=Sale.Status.CANCELLED).aggregate(
        current_month_orders=Count("id"),
        current_month_revenue=Coalesce(Sum("total_amount"), Decimal("0.00")),
    )

    return {
        "total_orders": totals["total_orders"],
        "total_revenue": f"{totals['total_revenue']:.2f}",
        "total_collected": f"{totals['total_collected']:.2f}",
        "total_pending": f"{totals['total_pending']:.2f}",
        "current_month_orders": month_totals["current_month_orders"],
        "current_month_revenue": f"{month_totals['current_month_revenue']:.2f}",
    }
