from decimal import Decimal
from rest_framework import serializers

from .models import Sale, SaleItem
from .services import create_sale


class SaleItemReadSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_sku = serializers.CharField(source="product.sku", read_only=True)

    class Meta:
        model = SaleItem
        fields = [
            "id",
            "product",
            "product_name",
            "product_sku",
            "quantity",
            "unit_price",
            "line_total",
        ]


class SaleItemCreateSerializer(serializers.ModelSerializer):
    unit_price = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        required=False,
    )

    class Meta:
        model = SaleItem
        fields = ["product", "quantity", "unit_price"]


class SaleReadSerializer(serializers.ModelSerializer):
    items = SaleItemReadSerializer(many=True, read_only=True)
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    employee_name = serializers.CharField(
        source="employee.full_name",
        read_only=True,
        default=None,
    )
    pending_amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        read_only=True,
    )

    class Meta:
        model = Sale
        fields = [
            "id",
            "invoice_number",
            "customer",
            "customer_name",
            "employee",
            "employee_name",
            "sale_date",
            "status",
            "payment_status",
            "total_amount",
            "paid_amount",
            "pending_amount",
            "notes",
            "items",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class SaleCreateSerializer(serializers.ModelSerializer):
    invoice_number = serializers.CharField(max_length=40, required=False, allow_blank=True)
    sale_date = serializers.DateTimeField(required=False)
    paid_amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        required=False,
        default=Decimal("0.00"),
    )
    items = SaleItemCreateSerializer(many=True)

    class Meta:
        model = Sale
        fields = [
            "invoice_number",
            "customer",
            "employee",
            "sale_date",
            "status",
            "paid_amount",
            "notes",
            "items",
        ]

    def validate_invoice_number(self, value):
        cleaned = value.strip().upper()
        if cleaned and Sale.objects.filter(invoice_number__iexact=cleaned).exists():
            raise serializers.ValidationError("This invoice number already exists.")
        return cleaned

    def create(self, validated_data):
        user = self.context["request"].user
        return create_sale(validated_data, user=user)


class RecordPaymentSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
