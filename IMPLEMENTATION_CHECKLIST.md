# وضعیت پروژه CARS

**آخرین به‌روزرسانی:** ۱۴۰۵/۰۹/۰۳ — همه‌ی موارد فهرست «باقی‌مانده» پیاده‌سازی شد.

## انجام‌شده
- **بک‌اند (کامل):** Django 5.2 + DRF، ۲۵ اپ دامنه، API نسخه‌بندی‌شده `/api/v1/`، Swagger، Celery، WebSocket، آداپتورهای پیامک/پرداخت/نقشه، `seed_demo` و `create_initial_admin`. ۵۰ تست pytest پاس، ruff بدون خطا.
- **فرانت‌اند (کامل):** طراحی RTL، وب‌سایت عمومی، احراز هویت، درگاه آزمایشی، و چهار پنل:
  - مشتری — ۳۶ صفحه
  - مکانیک `/mechanic` — ۳۳ صفحه (`features/panels/mechanic-*.tsx`)
  - تأمین‌کننده `/supplier` — ۲۸ صفحه (`features/panels/supplier.tsx`)
  - مدیریت `/admin` — ۳۴ صفحه (`features/panels/admin-*.tsx`)
  - اجزای مشترک پنل‌ها: `features/panels/kit.tsx` و `business.tsx`
- **استقرار:** `backend/Dockerfile`، `frontend/Dockerfile`، `docker-compose.yml`، `deploy/nginx/nginx.conf`، `.env.example`.
- **مستندات:** `README.md` و `docs/*`.
- **تست فرانت:** vitest (۸ تست). `tsc` بدون خطا و `next build` موفق.

## راستی‌آزمایی انجام‌شده
- همه‌ی GET های پنل‌ها با حساب‌های نمایشی روی بک‌اند محلی ۲۰۰ برگرداندند؛ چند مسیر نوشتن (تعمیر، قلم، برآورد، کوپن، هزینه، کالا) هم تست شد و دو فیلد الزامی (خدمت کاتالوگ، شهر تحویل RFQ) اصلاح شد.
- **انجام‌نشده:** Docker در این محیط نصب نبود؛ `docker compose build/up` اجرا نشده است. تست مرورگری (کلیک‌خوردن UI) برای پنل‌های جدید انجام نشده؛ فقط تایپ‌چک، build و فراخوانی API.

## اجرای محلی
- بک‌اند: `cd backend && .venv/bin/python manage.py runserver`
- فرانت: `cd frontend && npm run dev`
- حساب‌های نمایشی (فقط توسعه) با رمز `Demo@12345`: مدیر `09120000001`، مشتری `09121111111`، مکانیک `09122222221`، تأمین‌کننده `09123333331`.
