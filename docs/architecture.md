# معماری

## بک‌اند (`backend/`)
- `config/` — تنظیمات، URL اصلی (`/api/v1/`)، ASGI/WebSocket، Celery.
- `apps/` — ۲۵ اپ دامنه: `accounts`، `customers`، `vehicles`، `maintenance`، `services`، `workshops`، `appointments`، `repairs`، `suppliers`، `catalog`، `inventory`، `procurement` (RFQ)، `orders`، `finance`، `subscriptions`، `promotions`، `reviews`، `warranties`، `messaging`، `notifications`، `support`، `search`، `analytics`، `administration`، `audit_logs`.
- هر اپ: `models.py`، `serializers.py`، `services.py` (منطق کسب‌وکار و تراکنش‌ها)، `views.py` (نازک)، `urls.py`.
- `common/` — مجوزها (`IsActiveAccount`، `IsAdminRole`…)، خطاها (`BusinessError`)، ممیزی (`log_action`)، اعتبارسنجی فایل.
- پول به‌صورت عدد صحیح تومان ذخیره می‌شود؛ نرخ‌ها به‌صورت «صدم درصد» (bp).
- تغییرات حساس (پرداخت، موجودی، تسویه، وضعیت سفارش) داخل تراکنش و با قفل ردیف انجام و در لاگ ممیزی ثبت می‌شود.
- درگاه‌ها (پیامک، پرداخت، نقشه) از طریق آداپتور و با حالت توسعه‌ی بدون وابستگی خارجی.

## فرانت‌اند (`frontend/src/`)
- `app/` — مسیرها: `(public)`، `(auth)`، `customer/`، `mechanic/`، `supplier/`، `admin/`، `payment/`.
- `components/ui` و `components/shared` — اجزای پایه؛ `tables/resource-list.tsx` (جدول + جستجو + فیلتر + ساخت/ویرایش/حذف) و `forms/form-builder.tsx` (فرم داده‌محور) ستون فقرات اکثر صفحات هستند.
- `components/layouts/nav.ts` — تعریف منوی هر پنل و نقش‌های مجاز (`PanelShell` دسترسی را اعمال می‌کند).
- `features/` — منطق صفحات: `panels/` (مکانیک، تأمین‌کننده، مدیریت و مشترک‌ها)، `finance/`، `marketplace/`، `workshops/`، `common/`.
- `lib/api.ts` — کلاینت با تازه‌سازی خودکار توکن و خطاهای یکدست؛ `hooks/use-api.ts` — لایه‌ی TanStack Query.

## دسترسی
نقش‌ها: `customer`، `mechanic`، `workshop_owner`، `workshop_staff`، `supplier`، `supplier_staff`، `admin`، `support`.
دسترسی‌های ریزتر کارکنان تعمیرگاه/تأمین‌کننده با کدهای permission (مثل `repairs.manage`، `finance.view`) در بک‌اند اعمال می‌شود؛ فرانت‌اند فقط تجربه‌ی کاربری را تنظیم می‌کند و هرگز مرجع امنیت نیست.
