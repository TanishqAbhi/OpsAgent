from decimal import Decimal
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.activity_logs.models import ActivityLog
from apps.customers.models import Customer
from apps.employees.models import Employee
from apps.products.models import Product

from .models import ApprovalRequest, Notification, Task

User = get_user_model()


class TaskAndApprovalAPITests(APITestCase):
    def setUp(self):
        self.admin_user = User.objects.create_user(
            username="task_admin",
            email="task_admin@company.com",
            password="StrongPass123!",
            role=User.Role.ADMIN,
        )
        self.emp_user_1 = User.objects.create_user(
            username="task_emp_1",
            email="task_emp_1@company.com",
            password="StrongPass123!",
            role=User.Role.EMPLOYEE,
        )
        self.emp_user_2 = User.objects.create_user(
            username="task_emp_2",
            email="task_emp_2@company.com",
            password="StrongPass123!",
            role=User.Role.EMPLOYEE,
        )
        self.emp_1 = Employee.objects.create(
            user=self.emp_user_1,
            employee_code="EMP-T1",
            full_name="Emp One",
            email="emp1@company.com",
            department="Sales",
            position="Rep",
        )
        self.emp_2 = Employee.objects.create(
            user=self.emp_user_2,
            employee_code="EMP-T2",
            full_name="Emp Two",
            email="emp2@company.com",
            department="Sales",
            position="Rep",
        )
        self.customer = Customer.objects.create(
            name="Rahul Patel",
            email="rahul.p@client.com",
            company="Patel Traders",
        )
        self.product = Product.objects.create(
            sku="PRD-T1",
            name="CRM Module",
            category="Software",
            unit_price=Decimal("300.00"),
            stock_quantity=15,
        )
        self.task_1 = Task.objects.create(
            title="Follow up with Rahul",
            assigned_to=self.emp_1,
            customer=self.customer,
            priority=Task.Priority.HIGH,
            created_by=self.admin_user,
        )
        self.task_2 = Task.objects.create(
            title="Internal audit review",
            assigned_to=self.emp_2,
            created_by=self.admin_user,
        )

    def test_employee_only_sees_assigned_tasks_and_cannot_delete(self):
        self.client.force_authenticate(user=self.emp_user_1)
        list_url = reverse("task-list")
        resp = self.client.get(list_url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["count"], 1)
        self.assertEqual(resp.data["results"][0]["title"], "Follow up with Rahul")

        other_url = reverse("task-detail", kwargs={"pk": self.task_2.pk})
        self.assertEqual(self.client.get(other_url).status_code, status.HTTP_404_NOT_FOUND)

        own_url = reverse("task-detail", kwargs={"pk": self.task_1.pk})
        patch_resp = self.client.patch(
            own_url, {"status": Task.Status.COMPLETED}, format="json"
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.task_1.refresh_from_db()
        self.assertIsNotNone(self.task_1.completed_at)

        reassign_resp = self.client.patch(
            own_url, {"assigned_to": self.emp_2.id}, format="json"
        )
        self.assertEqual(reassign_resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete(own_url).status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_manage_all_tasks(self):
        self.client.force_authenticate(user=self.admin_user)
        resp = self.client.get(reverse("task-list"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["count"], 2)

        create_resp = self.client.post(
            reverse("task-list"),
            {
                "title": "Send Q4 renewal quote",
                "assigned_to": self.emp_2.id,
                "customer": self.customer.id,
                "priority": Task.Priority.URGENT,
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)

    def test_approval_workflow_requires_admin_and_executes_safely(self):
        approvals_url = reverse("approval-request-list")
        self.client.force_authenticate(user=self.emp_user_1)

        create_resp = self.client.post(
            approvals_url,
            {
                "action_type": ApprovalRequest.ActionType.CREATE_TASK,
                "title": "Create follow-up task for Rahul",
                "description": "Pending payment reminder",
                "payload": {
                    "title": "Collect Rahul pending balance",
                    "customer_id": self.customer.id,
                    "assigned_to_id": self.emp_1.id,
                    "priority": "high",
                },
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        approval_id = create_resp.data["id"]

        approve_url = reverse("approval-request-approve", kwargs={"pk": approval_id})
        emp_approve = self.client.post(approve_url, {}, format="json")
        self.assertEqual(emp_approve.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.admin_user)
        admin_approve = self.client.post(
            approve_url, {"review_notes": "Approved for follow-up"}, format="json"
        )
        self.assertEqual(admin_approve.status_code, status.HTTP_200_OK)
        self.assertEqual(admin_approve.data["status"], ApprovalRequest.Status.APPROVED)
        self.assertEqual(admin_approve.data["reviewed_by"], self.admin_user.id)
        self.assertTrue(
            Task.objects.filter(title="Collect Rahul pending balance").exists()
        )
        self.assertTrue(
            ActivityLog.objects.filter(
                action="approval_approved", target_id=str(approval_id)
            ).exists()
        )

        # Duplicate approval should be rejected
        second_approve = self.client.post(approve_url, {}, format="json")
        self.assertEqual(second_approve.status_code, status.HTTP_400_BAD_REQUEST)

    def test_approval_reject_and_notification_execution(self):
        approvals_url = reverse("approval-request-list")
        self.client.force_authenticate(user=self.admin_user)

        # Test reject on customer update
        cust_req = self.client.post(
            approvals_url,
            {
                "action_type": ApprovalRequest.ActionType.UPDATE_CUSTOMER,
                "title": "Update Rahul status",
                "payload": {
                    "customer_id": self.customer.id,
                    "updates": {"status": "inactive"},
                },
            },
            format="json",
        )
        self.assertEqual(cust_req.status_code, status.HTTP_201_CREATED)
        reject_url = reverse(
            "approval-request-reject", kwargs={"pk": cust_req.data["id"]}
        )
        reject_resp = self.client.post(
            reject_url, {"review_notes": "Customer is still active"}, format="json"
        )
        self.assertEqual(reject_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(reject_resp.data["status"], ApprovalRequest.Status.REJECTED)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.status, Customer.Status.ACTIVE)

        # Test send_notification approval
        notif_req = self.client.post(
            approvals_url,
            {
                "action_type": ApprovalRequest.ActionType.SEND_NOTIFICATION,
                "title": "Notify Emp One",
                "payload": {
                    "recipient_user_id": self.emp_user_1.id,
                    "title": "Target Reminder",
                    "message": "Please close pending deals.",
                },
            },
            format="json",
        )
        self.assertEqual(notif_req.status_code, status.HTTP_201_CREATED)
        approve_notif = self.client.post(
            reverse("approval-request-approve", kwargs={"pk": notif_req.data["id"]}),
            {},
            format="json",
        )
        self.assertEqual(approve_notif.status_code, status.HTTP_200_OK)
        self.assertEqual(Notification.objects.filter(recipient=self.emp_user_1).count(), 1)
