from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsAdminRole, IsEmployeeOrAdmin

from .models import Sale
from .serializers import (
    RecordPaymentSerializer,
    SaleCreateSerializer,
    SaleReadSerializer,
)
from .services import cancel_sale, get_sales_summary, record_sale_payment


class SaleViewSet(viewsets.ModelViewSet):
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = [
        "invoice_number",
        "customer__name",
        "customer__email",
        "employee__full_name",
    ]
    ordering_fields = ["sale_date", "total_amount", "paid_amount", "created_at"]
    ordering = ["-sale_date", "-created_at"]

    def get_permissions(self):
        if self.action in (
            "list",
            "retrieve",
            "create",
            "record_payment",
            "summary",
        ):
            return [IsEmployeeOrAdmin()]
        return [IsAdminRole()]

    def get_serializer_class(self):
        if self.action == "create":
            return SaleCreateSerializer
        if self.action == "record_payment":
            return RecordPaymentSerializer
        return SaleReadSerializer

    def get_queryset(self):
        queryset = Sale.objects.select_related(
            "customer", "employee", "created_by"
        ).prefetch_related("items__product")

        status_param = self.request.query_params.get("status")
        if status_param:
            queryset = queryset.filter(status=status_param)

        payment_status = self.request.query_params.get("payment_status")
        if payment_status:
            queryset = queryset.filter(payment_status=payment_status)

        customer_id = self.request.query_params.get("customer")
        if customer_id and customer_id.isdigit():
            queryset = queryset.filter(customer_id=int(customer_id))

        employee_id = self.request.query_params.get("employee")
        if employee_id and employee_id.isdigit():
            queryset = queryset.filter(employee_id=int(employee_id))

        start_date = self.request.query_params.get("start_date")
        if start_date:
            queryset = queryset.filter(sale_date__date__gte=start_date)

        end_date = self.request.query_params.get("end_date")
        if end_date:
            queryset = queryset.filter(sale_date__date__lte=end_date)

        return queryset

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sale = serializer.save()
        output = SaleReadSerializer(sale, context={"request": request})
        return Response(output.data, status=status.HTTP_201_CREATED)

    def destroy(self, request, *args, **kwargs):
        sale = self.get_object()
        if sale.status != Sale.Status.CANCELLED:
            return Response(
                {
                    "detail": (
                        "Cancel the sale before deleting it so inventory is restored."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=["post"], url_path="record-payment")
    def record_payment(self, request, pk=None):
        sale = self.get_object()
        serializer = RecordPaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated_sale = record_sale_payment(
            sale, amount=serializer.validated_data["amount"]
        )
        return Response(SaleReadSerializer(updated_sale).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        sale = self.get_object()
        updated_sale = cancel_sale(sale)
        return Response(SaleReadSerializer(updated_sale).data)

    @action(detail=False, methods=["get"])
    def summary(self, request):
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")
        return Response(get_sales_summary(start_date=start_date, end_date=end_date))
