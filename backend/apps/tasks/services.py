from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.exceptions import ValidationError

from apps.activity_logs.models import ActivityLog
from apps.activity_logs.services import log_activity
from apps.customers.models import Customer
from apps.employees.models import Employee
from apps.products.models import Product

from .models import ApprovalRequest, Notification, Task

User = get_user_model()

ALLOWED_CUSTOMER_UPDATE_FIELDS = {
    "name",
    "email",
    "phone",
    "company",
    "address",
    "status",
    "notes",
}


def validate_approval_payload(action_type, payload):
    if not isinstance(payload, dict):
        raise ValidationError({"payload": "Payload must be a JSON object."})

    if action_type == ApprovalRequest.ActionType.CREATE_TASK:
        title = str(payload.get("title", "")).strip()
        if not title:
            raise ValidationError({"payload": "Task 'title' is required."})
        priority = payload.get("priority", Task.Priority.MEDIUM)
        if priority not in Task.Priority.values:
            raise ValidationError({"payload": f"Invalid task priority '{priority}'."})
        if payload.get("customer_id") and not Customer.objects.filter(
            pk=payload["customer_id"]
        ).exists():
            raise ValidationError({"payload": "Target customer does not exist."})
        if payload.get("assigned_to_id") and not Employee.objects.filter(
            pk=payload["assigned_to_id"]
        ).exists():
            raise ValidationError({"payload": "Target employee does not exist."})

    elif action_type == ApprovalRequest.ActionType.UPDATE_CUSTOMER:
        customer_id = payload.get("customer_id")
        updates = payload.get("updates")
        if not customer_id or not Customer.objects.filter(pk=customer_id).exists():
            raise ValidationError({"payload": "Valid 'customer_id' is required."})
        if not isinstance(updates, dict) or not updates:
            raise ValidationError({"payload": "Non-empty 'updates' object is required."})
        invalid_keys = set(updates.keys()) - ALLOWED_CUSTOMER_UPDATE_FIELDS
        if invalid_keys:
            raise ValidationError(
                {
                    "payload": (
                        f"Unsupported customer update fields: {sorted(invalid_keys)}"
                    )
                }
            )
        if "status" in updates and updates["status"] not in Customer.Status.values:
            raise ValidationError({"payload": "Invalid customer status value."})

    elif action_type == ApprovalRequest.ActionType.SEND_NOTIFICATION:
        if not str(payload.get("title", "")).strip():
            raise ValidationError({"payload": "Notification 'title' is required."})
        if not str(payload.get("message", "")).strip():
            raise ValidationError({"payload": "Notification 'message' is required."})
        recipient_id = payload.get("recipient_user_id")
        if recipient_id and not User.objects.filter(pk=recipient_id).exists():
            raise ValidationError({"payload": "Recipient user does not exist."})

    elif action_type == ApprovalRequest.ActionType.UPDATE_PRODUCT_STOCK:
        product_id = payload.get("product_id")
        stock_quantity = payload.get("stock_quantity")
        if not product_id or not Product.objects.filter(pk=product_id).exists():
            raise ValidationError({"payload": "Valid 'product_id' is required."})
        if not isinstance(stock_quantity, int) or isinstance(stock_quantity, bool) or stock_quantity < 0:
            raise ValidationError(
                {"payload": "'stock_quantity' must be a non-negative integer."}
            )
    else:
        raise ValidationError({"action_type": "Unsupported approval action type."})


def _execute_action(approval_request, admin_user):
    payload = approval_request.payload
    action_type = approval_request.action_type

    if action_type == ApprovalRequest.ActionType.CREATE_TASK:
        due_date = None
        if payload.get("due_date"):
            due_date = parse_datetime(str(payload["due_date"]))
            if due_date is None:
                raise ValidationError("Invalid ISO datetime format for 'due_date'.")

        task = Task.objects.create(
            title=str(payload["title"]).strip(),
            description=str(payload.get("description", "")).strip(),
            priority=payload.get("priority", Task.Priority.MEDIUM),
            due_date=due_date,
            assigned_to_id=payload.get("assigned_to_id"),
            customer_id=payload.get("customer_id"),
            created_by=approval_request.requested_by or admin_user,
        )
        return {"task_id": task.id, "title": task.title, "status": task.status}

    if action_type == ApprovalRequest.ActionType.UPDATE_CUSTOMER:
        customer = Customer.objects.select_for_update().get(pk=payload["customer_id"])
        updates = payload["updates"]
        for field, value in updates.items():
            if field == "email":
                normalized = str(value).strip().lower()
                if (
                    Customer.objects.filter(email__iexact=normalized)
                    .exclude(pk=customer.pk)
                    .exists()
                ):
                    raise ValidationError("Customer email is already in use.")
                setattr(customer, field, normalized)
            else:
                setattr(customer, field, value)
        customer.save()
        return {
            "customer_id": customer.id,
            "updated_fields": sorted(updates.keys()),
        }

    if action_type == ApprovalRequest.ActionType.SEND_NOTIFICATION:
        recipient_id = payload.get("recipient_user_id")
        if recipient_id:
            recipients = list(User.objects.filter(pk=recipient_id, is_active=True))
        elif approval_request.requested_by_id:
            recipients = [approval_request.requested_by]
        else:
            recipients = list(User.objects.filter(is_active=True))

        if not recipients:
            raise ValidationError("No active recipient found for notification.")

        notifications = Notification.objects.bulk_create(
            [
                Notification(
                    recipient=recipient,
                    title=str(payload["title"]).strip(),
                    message=str(payload["message"]).strip(),
                    created_by=admin_user,
                )
                for recipient in recipients
            ]
        )
        return {
            "notification_ids": [n.id for n in notifications],
            "recipient_count": len(notifications),
        }

    if action_type == ApprovalRequest.ActionType.UPDATE_PRODUCT_STOCK:
        product = Product.objects.select_for_update().get(pk=payload["product_id"])
        previous_stock = product.stock_quantity
        product.stock_quantity = payload["stock_quantity"]
        product.save(update_fields=["stock_quantity", "updated_at"])
        return {
            "product_id": product.id,
            "previous_stock": previous_stock,
            "new_stock": product.stock_quantity,
        }

    raise ValidationError("Unsupported approval action type.")


@transaction.atomic
def approve_and_execute_request(approval_request, admin_user, review_notes=""):
    locked = ApprovalRequest.objects.select_for_update().get(pk=approval_request.pk)
    if locked.status != ApprovalRequest.Status.PENDING:
        raise ValidationError(
            {"detail": f"Cannot approve request with status '{locked.status}'."}
        )

    validate_approval_payload(locked.action_type, locked.payload)

    try:
        with transaction.atomic():
            result = _execute_action(locked, admin_user)
    except (ValidationError, ObjectDoesNotExist, ValueError) as exc:
        locked.status = ApprovalRequest.Status.FAILED
        locked.reviewed_by = admin_user
        locked.reviewed_at = timezone.now()
        locked.review_notes = review_notes
        locked.execution_result = {"error": str(exc)}
        locked.save()

        log_activity(
            user=admin_user,
            action="approval_execution_failed",
            target_type="approval_request",
            target_id=locked.id,
            status=ActivityLog.Status.FAILED,
            details={"action_type": locked.action_type, "error": str(exc)},
        )
        return locked

    locked.status = ApprovalRequest.Status.APPROVED
    locked.reviewed_by = admin_user
    locked.reviewed_at = timezone.now()
    locked.review_notes = review_notes
    locked.execution_result = result
    locked.save()

    log_activity(
        user=admin_user,
        action="approval_approved",
        target_type="approval_request",
        target_id=locked.id,
        status=ActivityLog.Status.SUCCESS,
        details={"action_type": locked.action_type, "result": result},
    )
    return locked


@transaction.atomic
def reject_approval_request(approval_request, admin_user, review_notes=""):
    locked = ApprovalRequest.objects.select_for_update().get(pk=approval_request.pk)
    if locked.status != ApprovalRequest.Status.PENDING:
        raise ValidationError(
            {"detail": f"Cannot reject request with status '{locked.status}'."}
        )

    locked.status = ApprovalRequest.Status.REJECTED
    locked.reviewed_by = admin_user
    locked.reviewed_at = timezone.now()
    locked.review_notes = review_notes
    locked.save()

    log_activity(
        user=admin_user,
        action="approval_rejected",
        target_type="approval_request",
        target_id=locked.id,
        status=ActivityLog.Status.REJECTED,
        details={"action_type": locked.action_type, "review_notes": review_notes},
    )
    return locked
