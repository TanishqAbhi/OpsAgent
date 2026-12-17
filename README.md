# OpsAgent AI — AI Business Operations Automation Platform


## Important security and local setup notes

- The ZIP intentionally does not include `backend/.env`. Copy `backend/.env.example` to `backend/.env`, then replace the placeholder `SECRET_KEY` with a unique secret and add your own Gemini API key.
- Never commit or share `.env` files. The previously uploaded archive contained a populated `backend/.env`; revoke and regenerate that Gemini API key before using it again.
- For production, set `DEBUG=False`, a unique `SECRET_KEY`, restricted `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, and `CSRF_TRUSTED_ORIGINS`.
- AI chat and SQL-assistant requests use a longer client timeout because a tool-using agent may need more than one model round trip.

An enterprise SaaS platform built with **Django**, **Django REST Framework**, **LangGraph**, **LangChain**, and **React (Vite + Tailwind CSS)** where employees and administrators query live business data, generate reports, manage operations, and execute approval-gated workflows using natural language.

---

## Key Capabilities

- **Role-Based Authentication & Security**: Custom `User` model (`admin` and `employee`), JWT authentication (`SimpleJWT`), automatic token refresh with rotation, server-side logout blacklisting, and backend + frontend RBAC enforcement.
- **Executive & Employee Dashboards**: Live PostgreSQL/SQLite aggregated KPIs, Recharts monthly revenue & daily sales charts, top-performing products, low-stock alerts, recent transactions, and audit feeds.
- **Core Business Operations**: Full relational models and CRUD APIs for **Customers**, **Products**, **Sales** (`Sale` + `SaleItem` with atomic stock locking and payment tracking), **Employees**, and **Tasks**.
- **LangGraph Business Agent**: Orchestrates modular tools (`sales_analysis`, `customer_search`, `product_analysis`, `employee_performance`, `generate_report`, `create_task_approval`, `send_notification_approval`, `run_safe_sql`) while preserving multi-turn conversation history and tracking token usage.
- **Secure Natural-Language SQL Assistant**: Uses `sqlparse` to enforce single-statement read-only `SELECT` queries against a role-filtered table and column whitelist with automatic `LIMIT` clamping and query timeouts.
- **Human-in-the-Loop Approval System**: Sensitive actions (`create_task`, `update_customer`, `send_notification`, `update_product_stock`) require explicit Admin approval before execution and are recorded in an immutable `ActivityLog`.
- **Automated Business Reports**: Daily/weekly/monthly sales, customer activity, product performance, and employee performance reports with **JSON**, **CSV**, and **PDF** downloads.

### AI Business Tools (LangGraph)

1. `sales_analysis` — Overall, monthly, weekly, and daily sales revenue, collections, and pending balances.
2. `customer_search` — Customer lookup, pending payment filtering, and 60+ day purchase inactivity detection.
3. `product_analysis` — Top-revenue products, units sold, stock levels, and low-stock alerts.
4. `employee_performance` — Employee sales count, revenue generated, target attainment %, and completed/open tasks.
5. `generate_report` — Generates structured business report summaries with CSV and PDF export links.
6. `create_task_approval` — Submits a pending `ApprovalRequest` for task creation (requires Admin approval before a `Task` is created).
7. `send_notification_approval` — Submits a pending `ApprovalRequest` for user notifications (requires Admin approval before sending).
8. `run_safe_sql` — Executes strictly validated, read-only `SELECT` queries against role-approved tables and columns.

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 18, JavaScript, Vite, Tailwind CSS, React Router DOM, Axios, Recharts, Lucide React |
| **Backend** | Python 3.12, Django 5.1, Django REST Framework, SimpleJWT, django-cors-headers, ReportLab |
| **AI & Agents** | LangChain, LangGraph (`StateGraph` + `ToolNode`), Google Gemini (`langchain-google-genai`) or OpenAI (`langchain-openai`), `sqlparse` |
| **Database** | PostgreSQL (recommended for production) / SQLite (local development) |

---

## Architecture Overview

```text
React Frontend (Vite + Tailwind + Axios)
        │  JWT Bearer Auth + Auto Refresh
        ▼
Django REST Framework API (/api/*)
  ├── accounts/        (JWT auth, profiles, admin user management)
  ├── customers/       (CRM, purchase history, pending balances, 60d inactivity)
  ├── products/        (catalog, pricing, low-stock alerts, product metrics)
  ├── sales/           (atomic Sale + SaleItem, stock deduction, payment tracking)
  ├── employees/       (staff directory, targets, performance metrics)
  ├── tasks/           (Tasks, Human Approval Requests, Notifications)
  ├── reports/         (ORM-aggregated JSON, CSV, and PDF exports)
  ├── dashboard/       (real-time overview KPIs and chart series)
  ├── activity_logs/   (immutable audit trail)
  └── ai_assistant/    (LangGraph agent, modular tools, read-only SQL assistant)
        │
        ▼
PostgreSQL / SQLite Database
```

---

## Project Structure

```text
AI Business operations project/
├── .gitignore
├── README.md
├── docs/
│   ├── API_DOCUMENTATION.md
│   └── DEPLOYMENT.md
├── backend/
│   ├── .env.example
│   ├── manage.py
│   ├── requirements.txt
│   ├── config/
│   │   ├── settings.py
│   │   └── urls.py
│   └── apps/
│       ├── accounts/
│       ├── activity_logs/
│       ├── ai_assistant/
│       ├── customers/
│       ├── dashboard/
│       ├── employees/
│       ├── products/
│       ├── reports/
│       ├── sales/
│       └── tasks/
└── frontend/
    ├── .env.example
    ├── index.html
    ├── package.json
    ├── tailwind.config.js
    ├── vite.config.js
    └── src/
        ├── api/
        ├── components/
        ├── context/
        ├── pages/
        └── utils/
```

---

## Local Development Setup

### 1. Backend Setup (Django)

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create `backend/.env` from `backend/.env.example`:

```powershell
Copy-Item .env.example .env
```

Update `backend/.env` with your values:
- Set a strong `SECRET_KEY`.
- Keep `DB_ENGINE=sqlite` for quick local development, or set `DB_ENGINE=postgresql` with `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT`.
- Set `AI_PROVIDER=gemini` with `GEMINI_API_KEY=...` and `GEMINI_MODEL=gemini-3.5-flash-lite` (or `AI_PROVIDER=openai` with `OPENAI_API_KEY=...`).

Run migrations, create an admin user, and start the backend:

```powershell
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

> **Note:** In Django Admin (`/admin/`) or via `/api/accounts/users/`, ensure your superuser or initial admin account has `role = "admin"` (`is_superuser=True` is also recognized by `IsAdminRole`).

### 2. Frontend Setup (React + Vite)

In a second terminal:

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. Vite proxies `/api/*` requests directly to `http://127.0.0.1:8000`.

---

## Running Tests & Verification

### Backend Tests & Checks

```powershell
cd backend
.\venv\Scripts\python.exe manage.py check
.\venv\Scripts\python.exe manage.py test
```

### Frontend Production Build

```powershell
cd frontend
npm run build
```

---

## Documentation

- **API Reference**: [API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md)
- **Production Deployment Guide (Non-Docker)**: [DEPLOYMENT.md](docs/DEPLOYMENT.md)
