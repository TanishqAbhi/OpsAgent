# Production Deployment Guide (Non-Docker)

This guide covers deploying the Django backend, PostgreSQL database, and React frontend without Docker on a Linux (Ubuntu 24.04) or Windows Server environment.

---

## 1. PostgreSQL Database Setup

1. Install PostgreSQL and create a dedicated database and user:

```sql
CREATE DATABASE ai_business_ops;
CREATE USER opsagent_user WITH PASSWORD 'replace-with-strong-db-password';
ALTER ROLE opsagent_user SET client_encoding TO 'utf8';
ALTER ROLE opsagent_user SET default_transaction_isolation TO 'read committed';
ALTER ROLE opsagent_user SET timezone TO 'UTC';
GRANT ALL PRIVILEGES ON DATABASE ai_business_ops TO opsagent_user;
```

2. Verify the user can connect locally over TCP (`localhost:5432`).

---

## 2. Django Backend Deployment

### Environment Variables (`backend/.env`)

Create `backend/.env` (never commit this file to Git):

```env
SECRET_KEY=<generate-50+-char-random-secret>
DEBUG=False
ALLOWED_HOSTS=api.yourdomain.com,yourdomain.com

DB_ENGINE=postgresql
DB_NAME=ai_business_ops
DB_USER=opsagent_user
DB_PASSWORD=<strong-db-password>
DB_HOST=127.0.0.1
DB_PORT=5432

CORS_ALLOWED_ORIGINS=https://yourdomain.com

AI_PROVIDER=gemini
GEMINI_API_KEY=<your-gemini-api-key>
GEMINI_MODEL=gemini-3.5-flash-lite
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini
AI_RATE_LIMIT=30/hour
AI_SQL_ROW_LIMIT=50
AI_SQL_TIMEOUT_SECONDS=5
```

### Install & Migrate

```bash
cd /var/www/opsagent/backend
python3.12 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
pip install gunicorn

python manage.py migrate
python manage.py collectstatic --noinput
python manage.py check --deploy
python manage.py createsuperuser
```

*(Ensure the initial admin user has `role = "admin"` in Django Admin or via shell.)*

### Systemd Service (`/etc/systemd/system/opsagent-backend.service`)

```ini
[Unit]
Description=OpsAgent AI Django Backend
After=network.target postgresql.service

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/opsagent/backend
EnvironmentFile=/var/www/opsagent/backend/.env
ExecStart=/var/www/opsagent/backend/venv/bin/gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 3 --timeout 60
Restart=always

[Install]
WantedBy=multi-user.target
```

Enable and start the service:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now opsagent-backend
```

*(On Windows Server, install `waitress` and run `waitress-serve --host=127.0.0.1 --port=8000 config.wsgi:application` behind IIS/Nginx.)*

---

## 3. React Frontend Build

Set `frontend/.env` before building if your API lives on a separate origin, or keep `/api` if Nginx proxies `/api/` on the same domain:

```env
VITE_API_BASE_URL=/api
```

Build static production assets:

```bash
cd /var/www/opsagent/frontend
npm ci
npm run build
```

This generates the optimized static bundle in `frontend/dist/`.

---

## 4. Nginx Reverse Proxy & Static Hosting

Create `/etc/nginx/sites-available/opsagent`:

```nginx
server {
    listen 80;
    server_name yourdomain.com;

    root /var/www/opsagent/frontend/dist;
    index index.html;

    # Proxy API & Django Admin requests to Gunicorn
    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 60s;
    }

    location /static/ {
        alias /var/www/opsagent/backend/staticfiles/;
    }

    # React SPA client-side routing fallback
    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

Enable the site, test Nginx config, and configure HTTPS with Certbot:

```bash
sudo ln -s /etc/nginx/sites-available/opsagent /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
sudo certbot --nginx -d yourdomain.com
```

---

## 5. Security Checklist Before Launch

- Confirm `DEBUG=False` and a unique `SECRET_KEY` in `backend/.env`.
- Verify `.env` files and API keys are listed in `.gitignore` and excluded from Git commits.
- Restrict `ALLOWED_HOSTS` and `CORS_ALLOWED_ORIGINS` to your production domain(s).
- Use HTTPS (`certbot`) in production so JWT tokens and credentials are encrypted in transit.
- Restrict PostgreSQL access to localhost or private VPC subnets only.
