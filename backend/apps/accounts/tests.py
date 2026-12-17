from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()


class AuthenticationAndRBACTests(APITestCase):
    def setUp(self):
        self.register_url = reverse("account-register")
        self.login_url = reverse("account-login")
        self.refresh_url = reverse("token-refresh")
        self.logout_url = reverse("account-logout")
        self.profile_url = reverse("account-profile")
        self.change_password_url = reverse("change-password")
        self.users_url = reverse("admin-user-list")

        self.admin_user = User.objects.create_user(
            username="admin_user",
            email="admin@company.com",
            password="StrongPass123!",
            role=User.Role.ADMIN,
            department="Operations",
        )
        self.employee_user = User.objects.create_user(
            username="emp_user",
            email="employee@company.com",
            password="StrongPass123!",
            role=User.Role.EMPLOYEE,
            department="Sales",
        )

    def test_public_registration_creates_employee_only(self):
        payload = {
            "username": "new_emp",
            "email": "new_emp@company.com",
            "password": "ComplexPassword99!",
            "password_confirm": "ComplexPassword99!",
            "first_name": "Aarav",
            "last_name": "Sharma",
            "role": "admin",
        }
        response = self.client.post(self.register_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(response.data["user"]["role"], User.Role.EMPLOYEE)

        created_user = User.objects.get(username="new_emp")
        self.assertNotEqual(created_user.password, "ComplexPassword99!")
        self.assertTrue(created_user.check_password("ComplexPassword99!"))

    def test_login_with_username_and_email(self):
        resp_username = self.client.post(
            self.login_url,
            {"username": "emp_user", "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(resp_username.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_username.data["user"]["username"], "emp_user")

        resp_email = self.client.post(
            self.login_url,
            {"username": "employee@company.com", "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(resp_email.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_email.data["user"]["email"], "employee@company.com")

    def test_login_fails_with_wrong_password(self):
        response = self.client.post(
            self.login_url,
            {"username": "emp_user", "password": "WrongPassword!"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_profile_requires_auth_and_blocks_role_escalation(self):
        unauth = self.client.get(self.profile_url)
        self.assertEqual(unauth.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(user=self.employee_user)
        response = self.client.patch(
            self.profile_url,
            {"first_name": "Riya", "role": "admin"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.employee_user.refresh_from_db()
        self.assertEqual(self.employee_user.first_name, "Riya")
        self.assertEqual(self.employee_user.role, User.Role.EMPLOYEE)

    def test_change_password_flow(self):
        self.client.force_authenticate(user=self.employee_user)
        response = self.client.post(
            self.change_password_url,
            {
                "current_password": "StrongPass123!",
                "new_password": "UpdatedPass456!",
                "new_password_confirm": "UpdatedPass456!",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.client.force_authenticate(user=None)
        login_response = self.client.post(
            self.login_url,
            {"username": "emp_user", "password": "UpdatedPass456!"},
            format="json",
        )
        self.assertEqual(login_response.status_code, status.HTTP_200_OK)

    def test_logout_blacklists_refresh_token(self):
        login_resp = self.client.post(
            self.login_url,
            {"username": "emp_user", "password": "StrongPass123!"},
            format="json",
        )
        access = login_resp.data["access"]
        refresh = login_resp.data["refresh"]

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        logout_resp = self.client.post(
            self.logout_url, {"refresh": refresh}, format="json"
        )
        self.assertEqual(logout_resp.status_code, status.HTTP_200_OK)

        refresh_resp = self.client.post(
            self.refresh_url, {"refresh": refresh}, format="json"
        )
        self.assertEqual(refresh_resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_role_based_access_for_user_management(self):
        self.client.force_authenticate(user=self.employee_user)
        emp_resp = self.client.get(self.users_url)
        self.assertEqual(emp_resp.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.admin_user)
        admin_resp = self.client.get(self.users_url)
        self.assertEqual(admin_resp.status_code, status.HTTP_200_OK)

        create_resp = self.client.post(
            self.users_url,
            {
                "username": "second_admin",
                "email": "admin2@company.com",
                "password": "AdminPassword99!",
                "role": User.Role.ADMIN,
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_resp.data["role"], User.Role.ADMIN)

        detail_url = reverse("admin-user-detail", kwargs={"pk": self.employee_user.pk})
        patch_resp = self.client.patch(
            detail_url, {"role": User.Role.ADMIN}, format="json"
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.employee_user.refresh_from_db()
        self.assertEqual(self.employee_user.role, User.Role.ADMIN)
