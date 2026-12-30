# امنیت CARS

این سند می‌گوید چه کنترل‌هایی **واقعاً پیاده شده‌اند**، چطور تست شده‌اند، و چه چیزهایی هنوز باقی است. الهام اصلی، پروژه‌ی `behneshan_platform` بود (کوکی httpOnly برای refresh، چرخش توکن، سقف تلاش OTP، `NUM_PROXIES`، هدرهای امنیتی، بکاپ و دیپلوی با برگشت)؛ موارد بیشتر از آن هم اضافه شد.

## مدل تهدید (خلاصه)
| تهدید | کنترل |
|---|---|
| دزدیده‌شدن توکن با XSS یا افزونه‌ی آلوده | refresh فقط در کوکی `httpOnly` است؛ access فقط در حافظه و ۱۵ دقیقه‌ای؛ CSP با `connect-src 'self'` خروج داده را می‌بندد |
| CSRF روی endpointهای کوکی‌دار | `SameSite=Strict` + بررسی `Origin`/`Sec-Fetch-Site` در BFF |
| تصاحب حساب مدیر/پشتیبان با رمز یا OTP لو رفته | **تأیید دومرحله‌ای (TOTP) اجباری** برای نقش‌های `admin` و `support` (بخش پایین) |
| حدس‌زدن کد OTP | سقف ۵ تلاش برای هر کد (بک‌اند)، throttle جدا برای OTP |
| حمله‌ی brute-force به رمز | throttle در هر IP + **قفل موقت در هر شماره** پس از ۵ شکست (۱۵ دقیقه)؛ ورود با OTP همچنان باز است تا قربانی قفل نشود |
| جعل IP برای دور زدن throttle | Nginx هدر `X-Forwarded-For` را بازنویسی می‌کند؛ بک‌اند دقیقاً یک پروکسی را معتبر می‌داند (`TRUSTED_PROXY_COUNT=1`) |
| تکرار (replay) توکن دزدیده‌شده | چرخش refresh با blacklist؛ خروج، refresh را باطل می‌کند (حتی اگر access منقضی شده باشد) |
| لو رفتن JWT در URL/لاگ | WebSocket با **تیکت یک‌بارمصرف ۳۰ ثانیه‌ای** احراز می‌شود، نه توکن در query |
| Cross-site WebSocket hijacking | `AllowedHostsOriginValidator` روی WebSocket |
| شمارش کاربران با زمان پاسخ | برای شماره‌ی ناشناس هم یک hash ساختگی بررسی می‌شود |
| دسترسی به پنل ادمین Django / Swagger | در production خاموش‌اند (`DJANGO_ADMIN_ENABLED`, `API_DOCS_ENABLED`) و Nginx هم ۴۰۴ می‌دهد |
| آپلود مخرب | اعتبارسنجی امضا/نوع/حجم؛ فایل‌های خصوصی فقط با لینک امضاشده؛ `/media/` با `nosniff` و CSP محدود سرو می‌شود |
| دیتابیس/Redis از بیرون | هیچ پورتی جز Nginx منتشر نمی‌شود؛ Redis رمز دارد |
| آسیب‌پذیری وابستگی‌ها | همه‌ی وابستگی‌های production ارتقا یافتند (پایین) |

## معماری احراز هویت
```
مرورگر ──(کوکی httpOnly: cars_refresh، Path=/bff/auth)──> Next BFF (/bff/auth/*) ──> Django /api/v1/auth/*
        <── {access, user} (access فقط در حافظه)
```
- `POST /bff/auth/login | login-otp | register`: رمز/OTP را به بک‌اند می‌فرستد؛ refresh را در کوکی می‌گذارد و فقط `access` و `user` را به جاوااسکریپت می‌دهد.
- `POST /bff/auth/refresh`: refresh از کوکی خوانده و چرخانده می‌شود. چند تب هم‌زمان نتیجه‌ی یکسان می‌گیرند (وگرنه توکن مصرف‌شده باعث خروج می‌شد).
- `POST /bff/auth/logout`: refresh را blacklist و کوکی را پاک می‌کند.
- کوکی `cars_session=1` فقط نشانه‌ی «احتمالاً نشست دارم» است (بدون راز)؛ `middleware.ts` با آن پنل‌ها را برای مهمان‌ها به صفحه‌ی ورود می‌برد. **این فقط تجربه‌ی کاربری است**؛ مرز امنیتی همیشه بک‌اند است و `PanelShell` هم نقش‌ها را چک می‌کند.
- کد: `frontend/src/app/bff/auth/[action]/route.ts`، `frontend/src/lib/server/session.ts`.

## تأیید دومرحله‌ای (2FA) برای مدیر و پشتیبان
- **اجباری** برای نقش‌های `MFA_REQUIRED_ROLES` (پیش‌فرض `admin,support`)، با برنامه‌های TOTP استاندارد (Google/Microsoft Authenticator، Authy و …). RFC 6238، ۶ رقم، ۳۰ ثانیه.
- **جریان ورود:** رمز یا OTP درست ⇒ برای کارکنان **هیچ توکنی صادر نمی‌شود**؛ فقط یک `mfa_token` امضاشده‌ی ۵ دقیقه‌ای. بعد:
  - ثبت‌نام‌شده: `POST /auth/mfa/verify/` با کد برنامه یا یک کد بازیابی ⇒ توکن‌ها.
  - بدون برنامه: `POST /auth/mfa/setup/` (کلید و QR) ⇒ `POST /auth/mfa/confirm/` ⇒ توکن‌ها + **۸ کد بازیابی** (فقط همان یک‌بار نمایش).
  - BFF در هیچ‌کدام از این مراحل کوکی نمی‌گذارد مگر وقتی توکن واقعی صادر شود.
- **ضدحمله:** هر کد TOTP فقط یک‌بار پذیرفته می‌شود (ضد replay)؛ ±۱ گام برای اختلاف ساعت؛ بعد از ۵ کد غلط، مرحله‌ی دوم ۱۵ دقیقه قفل می‌شود؛ `mfa_token` برای هدف خودش معتبر است (setup ≠ verify).
- **ذخیره:** راز TOTP با Fernet (AES) رمز می‌شود؛ کلید از `SECRET_KEY` یا `MFA_ENCRYPTION_KEY` ساخته می‌شود. کدهای بازیابی فقط به‌صورت hash نگه‌داری می‌شوند.
- **نقش بعد از ورود:** اگر کسی بعد از صدور نشست نقش مدیر بگیرد، refresh برایش رد می‌شود تا دوباره وارد شود و 2FA را راه‌اندازی کند.
- **بازیابی:** (۱) کد بازیابی؛ (۲) مدیر دیگری با `POST /admin/users/{id}/mfa-reset/` (دکمه‌ی «ریست ۲FA» در فهرست کاربران؛ نمی‌شود برای خود انجام داد، همه‌ی نشست‌های هدف بسته می‌شود و در لاگ ممیزی ثبت می‌شود)؛ (۳) آخرین راه: `python manage.py reset_mfa --phone 09...` روی سرور.
- **توسعه محلی:** حساب‌های نمایشی مدیر هم 2FA می‌خواهند. فقط برای دودِ محلی می‌توانید `MFA_ENFORCED=false` بگذارید؛ در production هرگز.
- **نکته:** ادمین Django (`/django-admin/`) در production خاموش است؛ اگر روشنش کنید، ورود آن از مسیر 2FA نمی‌گذرد.

## هدرهای امنیتی
- **فرانت (Next):** CSP، `X-Frame-Options: DENY`، `nosniff`، `Referrer-Policy`، `COOP`، `Permissions-Policy`، و HSTS با `ENABLE_HSTS=true`.
- **API (Django):** `Cache-Control: no-store` برای پاسخ‌های احراز‌شده، CSP «هیچ‌چیز» (`default-src 'none'`)، `nosniff`، `X-Frame-Options`. HSTS با `SECURE_HSTS_SECONDS`.
- **محدودیت CSP:** `script-src` ناچار `'unsafe-inline'` دارد (Next اسکریپت‌های درون‌خطی می‌سازد). CSP مبتنی بر nonce نیاز دارد همه‌ی صفحات داینامیک شوند؛ فعلاً کنار گذاشته شد.

## وابستگی‌ها (اسکن شده با `pip-audit` و `npm audit`)
- بک‌اند: Django 5.2.8 → **5.2.19**، DRF 3.16.1 → **3.18.3**، Pillow 11.3 → **13.0.0**، python-dotenv → **1.2.4**. نتیجه‌ی `pip-audit`: *No known vulnerabilities found*.
- فرانت: next → 15.5.29، sharp، zod 3 → **4.6.7**، vitest → 3.2.7؛ `postcss` با `overrides` روی 8.5.33 قفل شد. پس از این تغییرها `npm audit` نسخه‌ی قدیمی خودش روی lockfile خطای «Invalid package tree» می‌دهد (به‌خاطر `overrides`)، پس تأیید نهایی با `npm ls` انجام شد: هیچ postcss<8.5.33 و zod<4.6.7 باقی نیست.
- **باقی‌مانده:** خودِ `next` تا نسخه‌ی 16.4.6 یک هشدار «وابسته به postcss» در گزارش npm دارد؛ چون postcss را override کرده‌ایم، عملاً رفع است، ولی ارتقا به Next 16 (تغییر عمده) را برنامه‌ریزی کنید.
- هر ماه اجرا کنید: `cd backend && .venv/bin/pip-audit -r requirements/base.txt` و `cd frontend && npm audit --omit=dev`.

## بکاپ و استقرار (`deploy/ops/`)
- `backup.sh`: dump روزانه‌ی PostgreSQL + بررسی سلامت فایل (`pg_restore --list`)، media هفتگی، نگهداری ۱۴ نسخه، کپی بیرون از سرور با `OFFSITE_TARGET`.
- `restore-test.sh`: آخرین بکاپ را در دیتابیس موقت برمی‌گرداند و می‌شمارد؛ دیتابیس اصلی را لمس نمی‌کند. **بکاپ بدون تست بازیابی ارزش ندارد.**
- `deploy.sh`: بکاپ قبل از دیپلوی ← بیلد ← بالا آوردن ← چک `/health/` ← برگشت خودکار.
- کرون پیشنهادی: `15 3 * * * /path/to/cars/deploy/ops/backup.sh >> /var/log/cars-backup.log 2>&1`

## چک‌لیست قبل از انتشار
1. **TLS (ضروری).** بدون HTTPS، کد OTP و توکن‌ها متن ساده‌اند. پیکربندی آماده است: `deploy/nginx/nginx.tls.conf` (ریدایرکت ۸۰←۴۴۳، TLS 1.2/1.3، OCSP stapling، HSTS). مراحل: ۱) DNS دامنه را به سرور بزنید و استک را با HTTP بالا بیاورید؛ ۲) `LE_EMAIL=you@example.com ./deploy/ops/issue-cert.sh example.com www.example.com` (گواهی Let's Encrypt در `deploy/certs`)؛ ۳) در `.env`: `NGINX_CONF=./deploy/nginx/nginx.tls.conf`، `FRONTEND_URL=https://example.com`، `CORS_ALLOWED_ORIGINS` و `CSRF_TRUSTED_ORIGINS` با https؛ ۴) `docker compose up -d --build`؛ ۵) پس از اطمینان از کارکرد HTTPS: `ENABLE_HSTS=true` و `SECURE_HSTS_SECONDS=31536000`. تمدید: همان اسکریپت را در cron (روزی دو بار) اجرا کنید. اگر TLS در load balancer پایان می‌یابد، همان `nginx.conf` ساده را نگه دارید.
2. `.env`: `DJANGO_SECRET_KEY`، `POSTGRES_PASSWORD`، `REDIS_PASSWORD` را تصادفی بسازید (`python -c "import secrets;print(secrets.token_urlsafe(32))"`). **هرگز** مقدار واقعی را در `.env.example` نگذارید.
3. `APP_ENV=production`، `DJANGO_DEBUG=false`، `OTP_DEBUG_RETURN=false`، `PAYMENT_SANDBOX_ALLOWED=false`، `DJANGO_ALLOWED_HOSTS`، `CORS_ALLOWED_ORIGINS`، `CSRF_TRUSTED_ORIGINS` را مقداردهی کنید.
4. حساب‌های نمایشی (`seed_demo`) را روی production اجرا نکنید؛ مدیر اصلی را با `create_initial_admin` بسازید.
5. `./deploy/ops/backup.sh && ./deploy/ops/restore-test.sh` را یک‌بار اجرا کنید و کرون را بگذارید.
6. بعد از هر ارتقای وابستگی، تست‌ها را اجرا کنید: `pytest`, `npm test`.

## چیزهایی که هنوز نیستند (صادقانه)
- **2FA برای نقش‌های غیرمدیریتی** (مثلاً مالک تعمیرگاه/تأمین‌کننده که به پول دسترسی دارند) — فعلاً با `MFA_REQUIRED_ROLES` قابل افزودن است ولی فرانت فقط جریان ورود را پوشش می‌دهد؛ کلید سخت‌افزاری (WebAuthn) هم نیست.
- **TLS و HSTS** — آماده‌ی فعال‌سازی‌اند ولی گواهی را شما باید تهیه کنید.
- **WAF/CDN** و محافظت DDoS در لایه‌ی بالاتر.
- **لاگ متمرکز و هشدار** (مثلاً Sentry/Loki)، و مانیتورینگ آپتایم؛ `deploy/ops` فقط بکاپ و دیپلوی را پوشش می‌دهد.
- **CSP با nonce** (بالا) و **ارتقا به Next 16**.
- **اسکریپت‌های Docker/Nginx/بکاپ روی این ماشین اجرا نشده‌اند** (Docker نصب نبود): فقط سینتکس (`bash -n`، پارس YAML) و منطق بررسی شده. پیش از اتکا، روی سرور تست کنید.
