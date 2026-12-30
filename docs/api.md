# نقشه‌ی API

مستند کامل و قابل‌آزمون (فقط وقتی `API_DOCS_ENABLED=true`، پیش‌فرض فقط توسعه): `GET /api/docs/` (Swagger) و `/api/schema/`. همه‌ی مسیرها زیر `/api/v1/` هستند و با `Authorization: Bearer <access>` فراخوانی می‌شوند.

| حوزه | مسیر پایه | توضیح |
|---|---|---|
| احراز هویت | `auth/` | OTP، ثبت‌نام، ورود (رمز/OTP)، refresh، تغییر/بازیابی رمز، `me/` |
| مشتری | `customers/`، `vehicles/`، `maintenance/` | داشبورد، خودروها، برنامه سرویس، سوابق |
| نوبت و تعمیر (مشتری) | `appointments/`، `repairs/` | رزرو، پیگیری، تأیید برآورد |
| پنل تعمیرگاه | `workshops/me/*`، `appointments/workshop/`، `repairs/workshop/` | پروفایل، شعب، خدمات، کارکنان، تقویم، سفارش تعمیر، گزارش مالی |
| تأمین قطعه (تعمیرگاه) | `rfqs/`، `inventory/workshop/`، `finance/invoices/workshop/` | RFQ، انبار، فاکتور |
| پنل تأمین‌کننده | `suppliers/me/*`، `products/supplier/`، `inventory/supplier/`، `orders/supplier/`، `rfqs/supplier/` | کاتالوگ، موجودی، سفارش، استعلام |
| بازار و سفارش | `products/`، `orders/` | جستجو، سبد، پرداخت، مرجوعی |
| مالی | `finance/`، `subscriptions/`، `promotions/` | پرداخت، کیف پول، فاکتور، اشتراک، تخفیف |
| ارتباطات | `messages/`، `notifications/`، `support/`، `reviews/`، `warranties/` | گفتگو، اعلان، تیکت، نظر، گارانتی |
| مدیریت | `admin/*` | کاربران، احراز، نظارت، مالی، تنظیمات، ممیزی |

WebSocket: `/ws/notifications/` و `/ws/conversations/<id>/`.

قالب خطا: `{"error": {"code": "...", "message": "...", "details": {...}}}` — `details` در خطاهای اعتبارسنجی، خطاهای هر فیلد است.

## رمزگشایی VIN و قطعات خودرو
- `POST vehicles/decode-vin/` `{vin}` → پیشنهاد برند/مدل/تیپ/موتور/سال و تعداد قطعات کارخانه (چیزی ذخیره نمی‌شود).
- `GET|POST vehicles/{id}/parts/`، `PATCH|DELETE vehicles/{id}/parts/{pid}/`، `POST vehicles/{id}/parts/sync/` — قطعات ثبت‌شده روی خودرو (فقط مالک). تعمیرگاه‌های دارای دسترسی، قطعات را در `workshops/me/vehicles/{id}/` می‌بینند.
- مدیریت: `vehicles/vin-patterns/` (قواعد VIN) و `vehicles/part-specs/` (فهرست قطعات کارخانه برای هر مدل/تیپ).
- منطق: `backend/apps/vehicles/vin.py`. رمزگشایی ساختاری (WMI، سال مدل از نویسه‌ی دهم، رقم کنترلی) برای همه‌ی VINها معتبر است؛ شناخت مدل/تیپ و فهرست قطعات **داده‌محور** است و از جدول‌های `VinPattern` و `PartSpec` می‌آید. تنظیم مدیریتی `vin_provider` (پیش‌فرض `local`) می‌تواند `vincario` یا `nhtsa` باشد؛ این حالت‌ها شماره‌ی شاسی را به سرویس بیرونی می‌فرستند و فقط وقتی فراخوانی می‌شوند که هیچ قاعده‌ی داخلی (`VinPattern`) جواب نداده باشد. نتیجه به ازای هر VIN یک‌بار (با هش SHA-256) کش می‌شود تا هزینه‌ی استعلام تکرار نشود. کلیدهای `VINCARIO_API_KEY` و `VINCARIO_SECRET_KEY` فقط از متغیر محیطی خوانده می‌شوند.
- داده‌ی نمونه برای توسعه: `python manage.py load_sample_parts` (برچسب «نمونه» دارد؛ داده‌ی رسمی را اپراتور باید بارگذاری کند).
