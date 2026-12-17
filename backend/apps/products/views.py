from decimal import Decimal
from django.db.models import F, Q, Sum
from django.db.models.functions import Coalesce
from rest_framework import filters, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsAdminRole, IsEmployeeOrAdmin

from .models import Product
from .serializers import ProductSerializer


class ProductViewSet(viewsets.ModelViewSet):
    serializer_class = ProductSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["sku", "name", "category", "description"]
    ordering_fields = ["name", "unit_price", "stock_quantity", "total_revenue", "created_at"]
    ordering = ["name"]

    def get_permissions(self):
        if self.action in ("list", "retrieve", "performance"):
            return [IsEmployeeOrAdmin()]
        return [IsAdminRole()]

    def get_queryset(self):
        non_cancelled = ~Q(sale_items__sale__status="cancelled")
        queryset = Product.objects.annotate(
            units_sold=Coalesce(
                Sum("sale_items__quantity", filter=non_cancelled),
                0,
            ),
            total_revenue=Coalesce(
                Sum("sale_items__line_total", filter=non_cancelled),
                Decimal("0.00"),
            ),
        )

        category = self.request.query_params.get("category")
        if category:
            queryset = queryset.filter(category__iexact=category.strip())

        is_active = self.request.query_params.get("is_active")
        if is_active is not None:
            queryset = queryset.filter(is_active=(is_active.lower() == "true"))

        low_stock = self.request.query_params.get("low_stock")
        if low_stock and low_stock.lower() == "true":
            queryset = queryset.filter(stock_quantity__lte=F("low_stock_threshold"))

        return queryset

    @action(detail=True, methods=["get"])
    def performance(self, request, pk=None):
        product = self.get_object()
        estimated_profit = product.total_revenue - (
            product.cost_price * product.units_sold
        )
        return Response(
            {
                "product_id": product.id,
                "sku": product.sku,
                "name": product.name,
                "category": product.category,
                "unit_price": f"{product.unit_price:.2f}",
                "stock_quantity": product.stock_quantity,
                "is_low_stock": product.is_low_stock,
                "units_sold": product.units_sold,
                "total_revenue": f"{product.total_revenue:.2f}",
                "estimated_gross_profit": f"{estimated_profit:.2f}",
            }
        )
