from datetime import timedelta
from decimal import Decimal
from django.db.models import Count, DecimalField, ExpressionWrapper, F, Max, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsAdminRole, IsEmployeeOrAdmin

from .models import Customer
from .serializers import CustomerSerializer


class CustomerViewSet(viewsets.ModelViewSet):
    serializer_class = CustomerSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "email", "company", "phone"]
    ordering_fields = ["name", "created_at", "total_spent", "pending_balance"]
    ordering = ["-created_at"]

    def get_permissions(self):
        if self.action == "destroy":
            return [IsAdminRole()]
        return [IsEmployeeOrAdmin()]

    def get_queryset(self):
        non_cancelled = ~Q(sales__status="cancelled")
        pending_expr = ExpressionWrapper(
            F("sales__total_amount") - F("sales__paid_amount"),
            output_field=DecimalField(max_digits=12, decimal_places=2),
        )

        queryset = Customer.objects.annotate(
            total_purchases=Count("sales", filter=non_cancelled, distinct=True),
            total_spent=Coalesce(
                Sum("sales__total_amount", filter=non_cancelled),
                Decimal("0.00"),
            ),
            pending_balance=Coalesce(
                Sum(pending_expr, filter=non_cancelled),
                Decimal("0.00"),
            ),
            last_purchase_date=Max("sales__sale_date", filter=non_cancelled),
        )

        status_param = self.request.query_params.get("status")
        if status_param:
            queryset = queryset.filter(status=status_param)

        has_pending = self.request.query_params.get("has_pending_payment")
        if has_pending and has_pending.lower() == "true":
            queryset = queryset.filter(pending_balance__gt=0)

        inactive_days = self.request.query_params.get("inactive_days")
        if inactive_days and inactive_days.isdigit():
            cutoff = timezone.now() - timedelta(days=int(inactive_days))
            queryset = queryset.filter(
                Q(last_purchase_date__isnull=True) | Q(last_purchase_date__lt=cutoff)
            )

        return queryset

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(detail=True, methods=["get"])
    def purchases(self, request, pk=None):
        customer = self.get_object()
        sales = customer.sales.prefetch_related("items__product").order_by("-sale_date")

        history = []
        for sale in sales:
            history.append(
                {
                    "id": sale.id,
                    "invoice_number": sale.invoice_number,
                    "sale_date": sale.sale_date,
                    "status": sale.status,
                    "payment_status": sale.payment_status,
                    "total_amount": f"{sale.total_amount:.2f}",
                    "paid_amount": f"{sale.paid_amount:.2f}",
                    "pending_amount": f"{sale.pending_amount:.2f}",
                    "items_count": sale.items.count(),
                }
            )

        return Response(
            {
                "customer_id": customer.id,
                "customer_name": customer.name,
                "total_purchases": customer.total_purchases,
                "total_spent": f"{customer.total_spent:.2f}",
                "pending_balance": f"{customer.pending_balance:.2f}",
                "purchases": history,
            }
        )

    @action(detail=False, methods=["get"], url_path="pending-payments")
    def pending_payments(self, request):
        queryset = self.get_queryset().filter(pending_balance__gt=0).order_by(
            "-pending_balance"
        )
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
