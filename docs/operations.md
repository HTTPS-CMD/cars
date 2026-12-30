# پیکربندی و عملیات

## متغیرهای محیطی
فهرست کامل با توضیح در `.env.example`. موارد الزامی در محیط production: `DJANGO_SECRET_KEY`، `POSTGRES_PASSWORD`، `DJANGO_ALLOWED_HOSTS`، `CORS_ALLOWED_ORIGINS`، `CSRF_TRUSTED_ORIGINS`. هیچ کلید محرمانه‌ای در کد یا نمایش مدیریت وجود ندارد؛ صفحه‌ی «تنظیمات سامانه» فقط وضعیت پیکربندی سرویس‌ها را نشان می‌دهد.

## امنیت
- `OTP_DEBUG_RETURN` و `PAYMENT_SANDBOX_ALLOWED` در production باید `false` باشند (`OTP_DEBUG_RETURN` در production توسط تنظیمات اجباراً غیرفعال می‌شود؛ `PAYMENT_SANDBOX_ALLOWED` به‌طور پیش‌فرض در production خاموش است).
- فایل‌های خصوصی (`media/private/`) فقط با لینک امضاشده از API سرو می‌شوند؛ Nginx دسترسی مستقیم را مسدود می‌کند.
- Throttle برای ورود/OTP/API عمومی از طریق `THROTTLE_*` تنظیم می‌شود. اقدامات حساس مدیریت در لاگ ممیزی ثبت می‌شود.

## راه‌اندازی اولیه
```bash
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py create_initial_admin --help   # رمز از متغیر محیطی خوانده می‌شود
```

## کارهای زمان‌بندی‌شده (Celery beat)
۱۲ کار زمان‌بندی‌شده در `backend/config/celery.py` (beat_schedule) تعریف شده‌اند و تسک‌ها در `apps/*/tasks.py` هستند.

## پشتیبان‌گیری
پایگاه‌داده: `pg_dump` از سرویس `db`؛ فایل‌ها: volume با نام `media` (در production بهتر است storage backend ابری را با `STORAGE_BACKEND` تنظیم کنید).

## پایش
`GET /health/` وضعیت پایگاه‌داده و کش را برمی‌گرداند (در healthcheck داکر استفاده می‌شود).
