# CARS — پلتفرم یکپارچه خدمات خودرو و بازار قطعات یدکی

وب‌اپلیکیشن RTL فارسی با چهار پنل: **مشتری، تعمیرگاه (مکانیک)، تأمین‌کننده و مدیریت**، به‌همراه وب‌سایت عمومی.

| لایه | فناوری |
|---|---|
| بک‌اند | Django 5.2، DRF، Celery، Channels (WebSocket)، PostgreSQL، Redis |
| فرانت‌اند | Next.js 15 (App Router)، React 19، Tailwind، TanStack Query، Radix UI |
| استقرار | Docker Compose + Nginx |

## اجرای محلی

پیش‌نیاز: PostgreSQL و Redis محلی، Python 3.12+، Node 22+.

```bash
cp .env.example .env   # برای توسعه: APP_ENV=development، DJANGO_DEBUG=true، OTP_DEBUG_RETURN=true
cd backend && python -m venv .venv && .venv/bin/pip install -r requirements/dev.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed_demo          # داده و حساب‌های نمایشی (فقط توسعه)
.venv/bin/python manage.py runserver
```

```bash
cd frontend && npm install && npm run dev      # http://localhost:3000 — پروکسی /api به پورت ۸۰۰۰
```

حساب‌های نمایشی (رمز `Demo@12345`، فقط توسعه؛ مدیر در اولین ورود باید تأیید دومرحله‌ای را راه‌اندازی کند — برای دودِ سریع محلی `MFA_ENFORCED=false`): مدیر `09120000001`، مشتری `09121111111`، مکانیک `09122222221`، تأمین‌کننده `09123333331`.

## تست و کیفیت

```bash
cd backend && .venv/bin/python -m pytest && .venv/bin/ruff check .
cd frontend && npm run typecheck && npm test && npm run build
```

## استقرار با Docker

```bash
cp .env.example .env     # DJANGO_SECRET_KEY و POSTGRES_PASSWORD را حتماً مقدار دهید
docker compose up -d --build
docker compose exec backend python manage.py create_initial_admin --help
```

سرویس‌ها: `db`، `redis`، `backend` (uvicorn، HTTP+WebSocket)، `worker` و `beat` (Celery)، `frontend`، `nginx` (پورت `HTTP_PORT`).
برای HTTPS، TLS را در Nginx یا لایه‌ی جلوتر (load balancer) ختم کنید و `SECURE_COOKIES=true` را نگه دارید.

## مستندات
- [docs/architecture.md](docs/architecture.md) — معماری و ساختار کد
- [docs/api.md](docs/api.md) — نقشه‌ی APIها (Swagger در `/api/docs/` (فقط در توسعه))
- [docs/panels.md](docs/panels.md) — صفحات هر پنل و نحوه‌ی افزودن صفحه
- [docs/operations.md](docs/operations.md) — پیکربندی، امنیت و عملیات
- [SECURITY.md](SECURITY.md) — مدل امنیتی، کنترل‌های پیاده‌شده و چک‌لیست استقرار
