from decimal import Decimal
from rest_framework import serializers

from .models import Product


class ProductSerializer(serializers.ModelSerializer):
    is_low_stock = serializers.BooleanField(read_only=True)
    units_sold = serializers.IntegerField(read_only=True, default=0)
    total_revenue = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        read_only=True,
        default=Decimal("0.00"),
    )

    class Meta:
        model = Product
        fields = [
            "id",
            "sku",
            "name",
            "category",
            "description",
            "unit_price",
            "cost_price",
            "stock_quantity",
            "low_stock_threshold",
            "is_low_stock",
            "is_active",
            "units_sold",
            "total_revenue",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_sku(self, value):
        normalized = value.strip().upper()
        qs = Product.objects.filter(sku__iexact=normalized)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A product with this SKU already exists.")
        return normalized

    def validate_unit_price(self, value):
        if value <= 0:
            raise serializers.ValidationError("Unit price must be greater than zero.")
        return value
