# API Documentation

Base URL (local development): `http://127.0.0.1:8000/api`

## Authentication

Protected endpoints require a JWT access token in the `Authorization` header:

```http
Authorization: Bearer <access_token>
```

Access tokens expire after **60 minutes**; refresh tokens expire after **7 days** and rotate on every refresh (`BLACKLIST_AFTER_ROTATION=True`).

---

## 1. Health Check

### `GET /api/health/`
- **Auth**: Public (`AllowAny`)
- **Response (`200 OK`)**:
```json
{
  "status": "ok",
  "service": "ai-business-ops-backend"
}
```

---

## 2. Accounts & Authentication (`/api/accounts/`)

### `POST /api/accounts/register/`
Creates a new user with the `employee` role (public registration never grants `admin`).
- **Auth**: Public
- **Request**:
```json
{
  "username": "rohan",
  "email": "rohan@company.com",
  "password": "StrongPassword123!",
  "password_confirm": "StrongPassword123!",
  "first_name": "Rohan",
  "last_name": "Das",
  "department": "Sales",
  "job_title": "Account Executive"
}
```
- **Response (`201 Created`)**:
```json
{
  "message": "Registration successful.",
  "user": {
    "id": 2,
    "username": "rohan",
    "email": "rohan@company.com",
    "full_name": "Rohan Das",
    "role": "employee"
  },
  "access": "<jwt_access>",
  "refresh": "<jwt_refresh>"
}
```

### `POST /api/accounts/login/`
Accepts either `username` or `email` in the `username` field.
- **Auth**: Public
- **Request**:
```json
{
  "username": "rohan@company.com",
  "password": "StrongPassword123!"
}
```
- **Response (`200 OK`)**: Returns `{ "access": "...", "refresh": "...", "user": { ... } }`.

### `POST /api/accounts/token/refresh/`
- **Auth**: Public (requires valid refresh token)
- **Request**: `{ "refresh": "<jwt_refresh>" }`
- **Response (`200 OK`)**: `{ "access": "<new_access>", "refresh": "<new_rotated_refresh>" }`

### `POST /api/accounts/logout/`
Blacklists the provided refresh token.
- **Auth**: Authenticated
- **Request**: `{ "refresh": "<jwt_refresh>" }`
- **Response (`200 OK`)**: `{ "message": "Logged out successfully." }`

### `GET` / `PATCH /api/accounts/me/`
Retrieve or update the current user's profile (`first_name`, `last_name`, `email`, `phone`, `department`, `job_title`).
- **Auth**: Authenticated

### `POST /api/accounts/change-password/`
- **Auth**: Authenticated
- **Request**: `{ "current_password": "...", "new_password": "...", "new_password_confirm": "..." }`

### `GET` / `POST /api/accounts/users/` & `GET` / `PATCH /api/accounts/users/<id>/`
List, create, or update users (`role`, `is_active`, etc.).
- **Auth**: **Admin only** (`403 Forbidden` for employees)

---

## 3. Dashboard Analytics (`/api/dashboard/`)

### `GET /api/dashboard/overview/`
- **Auth**: Employee or Admin
- **Response (`200 OK`)**:
```json
{
  "summary": {
    "total_revenue": "3000.00",
    "total_collected": "1000.00",
    "total_pending_payments": "2000.00",
    "customers_with_pending_payments": 1,
    "total_sales": 1,
    "current_month_sales": 1,
    "current_month_revenue": "3000.00",
    "total_customers": 1,
    "active_customers": 1,
    "total_products": 1,
    "low_stock_products_count": 0,
    "total_employees": 1,
    "active_employees": 1,
    "pending_tasks": 1,
    "in_progress_tasks": 0,
    "completed_tasks": 0,
    "pending_approvals": 1
  },
  "monthly_revenue_chart": [{ "month": "2026-12", "revenue": 3000.0, "orders": 1 }],
  "sales_performance_chart": [{ "date": "2026-12-16", "revenue": 3000.0, "orders": 1 }],
  "top_products": [],
  "low_stock_products": [],
  "recent_transactions": [],
  "recent_activities": []
}
```

---

## 4. Customers (`/api/customers/`)

- `GET /api/customers/` — Paginated list with annotated `total_purchases`, `total_spent`, `pending_balance`, `last_purchase_date`.
  - Query params: `search`, `status` (`active|lead|inactive`), `has_pending_payment=true`, `inactive_days=60`, `ordering`.
- `POST /api/customers/` — Create customer (Employee or Admin).
- `GET` / `PATCH /api/customers/<id>/` — View or edit customer (Employee or Admin).
- `DELETE /api/customers/<id>/` — Delete customer (**Admin only**).
- `GET /api/customers/<id>/purchases/` — Customer purchase history & pending balance summary.
- `GET /api/customers/pending-payments/` — Paginated list of customers with `pending_balance > 0`.

---

## 5. Products (`/api/products/`)

- `GET /api/products/` — Paginated catalog with `units_sold`, `total_revenue`, `is_low_stock`.
  - Query params: `search`, `category`, `is_active`, `low_stock=true`, `ordering`.
- `POST` / `PATCH` / `DELETE /api/products/` — Create, update, delete products (**Admin only**).
- `GET /api/products/<id>/performance/` — Product revenue, units sold, and estimated gross profit.

---

## 6. Sales (`/api/sales/`)

- `GET /api/sales/` — Paginated sales with nested `items`.
  - Query params: `search`, `status`, `payment_status`, `customer`, `employee`, `start_date`, `end_date`.
- `POST /api/sales/` — Atomic multi-line sale creation (validates & deducts stock):
```json
{
  "customer": 1,
  "employee": 1,
  "paid_amount": "500.00",
  "notes": "Initial deposit",
  "items": [
    { "product": 1, "quantity": 2 }
  ]
}
```
- `POST /api/sales/<id>/record-payment/` — Record incremental payment: `{ "amount": "500.00" }`.
- `POST /api/sales/<id>/cancel/` — Cancel sale and restore product stock (**Admin only**).
- `GET /api/sales/summary/` — Aggregated revenue, collected, pending, and current-month totals.

---

## 7. Employees (`/api/employees/`)

- `GET /api/employees/` — Paginated employee list with `total_sales_count` and `total_revenue`.
- `POST` / `PATCH` / `DELETE /api/employees/` — Manage employee records (**Admin only**).
- `GET /api/employees/<id>/performance/` — Completed sales, revenue, average deal value, and target attainment %.

---

## 8. Tasks, Human Approvals & Notifications (`/api/tasks/`)

### Tasks
- `GET /api/tasks/` — Admins see all tasks; employees see tasks assigned to or created by them.
  - Query params: `search`, `status` (`pending|in_progress|completed|cancelled`), `priority` (`low|medium|high|urgent`), `assigned_to`, `customer`.
- `POST` / `PATCH /api/tasks/` — Create or update tasks (employees cannot reassign `assigned_to` to others).
- `DELETE /api/tasks/<id>/` — Delete task (**Admin only**).

### Human Approval Requests
- `GET /api/tasks/approvals/` — Admins see all; employees see own requests.
- `POST /api/tasks/approvals/` — Submit a sensitive action proposal (`create_task`, `update_customer`, `send_notification`, `update_product_stock`).
- `POST /api/tasks/approvals/<id>/approve/` — Approve & execute atomically (**Admin only**). Request: `{ "review_notes": "Approved" }`.
- `POST /api/tasks/approvals/<id>/reject/` — Reject without executing (**Admin only**).

### Notifications
- `GET /api/tasks/notifications/` — List notifications for current user.
- `POST /api/tasks/notifications/<id>/mark-read/` — Mark notification as read.

---

## 9. Reports (`/api/reports/`)

- `GET /api/reports/sales/?period=daily|weekly|monthly&start_date=YYYY-MM-DD&end_date=YYYY-MM-DD&export=json|csv|pdf`
- `GET /api/reports/customers/?inactive_days=60&export=json|csv|pdf`
- `GET /api/reports/products/?category=...&export=json|csv|pdf`
- `GET /api/reports/employees/?department=...&export=json|csv|pdf`

---

## 10. Activity Logs (`/api/activity-logs/`)

- `GET /api/activity-logs/` & `GET /api/activity-logs/<id>/` — Read-only (`POST`/`PATCH`/`DELETE` return `405 Method Not Allowed`). Admins see all logs; employees see their own.
  - Query params: `search`, `actor_type` (`user|ai_agent|system`), `status` (`success|failed|rejected`), `target_type`, `start_date`, `end_date`.

---

## 11. AI Assistant & SQL Assistant (`/api/ai/`)

- `POST /api/ai/chat/` *(Rate-limited: `30/hour` default)*
  - **Request**: `{ "message": "Which product generated the highest revenue?", "conversation_id": null }`
  - **Response (`200 OK`)**:
  ```json
  {
    "conversation_id": 1,
    "conversation_title": "Which product generated the highest revenue?",
    "user_message_id": 1,
    "assistant_message_id": 2,
    "reply": "Enterprise AI Pack generated the highest revenue at $3,000.00.",
    "tools_used": [{ "tool": "product_analysis", "status": "success", "summary": "Analyzed 1 product(s)." }],
    "structured_data": { "type": "table", "headers": ["SKU", "Name"], "rows": [] },
    "token_usage": { "prompt_tokens": 120, "completion_tokens": 45, "total_tokens": 165 }
  }
  ```
- `POST /api/ai/sql-assistant/` *(Rate-limited: `30/hour` default)*
  - **Request**: `{ "question": "Show me the top five customers by total purchases" }`
  - **Response (`200 OK`)**: `{ "question": "...", "sql": "SELECT ... LIMIT 5", "columns": [...], "rows": [...], "row_count": 5, "explanation": "..." }`
  - Rejects unsafe or disallowed SQL with `400 Bad Request`.
- `GET /api/ai/conversations/` & `GET` / `DELETE /api/ai/conversations/<id>/`
- `GET /api/ai/suggestions/`
- `GET /api/ai/usage/`
