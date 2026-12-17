from decimal import Decimal
from rest_framework import serializers

from .models import Customer


class CustomerSerializer(serializers.ModelSerializer):
    total_purchases = serializers.IntegerField(read_only=True, default=0)
    total_spent = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        read_only=True,
        default=Decimal("0.00"),
    )
    pending_balance = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        read_only=True,
        default=Decimal("0.00"),
    )
    last_purchase_date = serializers.DateTimeField(read_only=True, default=None)

    class Meta:
        model = Customer
        fields = [
            "id",
            "name",
            "email",
            "phone",
            "company",
            "address",
            "status",
            "notes",
            "created_by",
            "total_purchases",
            "total_spent",
            "pending_balance",
            "last_purchase_date",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_by", "created_at", "updated_at"]

    def validate_email(self, value):
        normalized = value.strip().lower()
        qs = Customer.objects.filter(email__iexact=normalized)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A customer with this email already exists.")
        return normalized
