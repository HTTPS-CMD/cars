import {
  BadgePercent, BarChart3, Bell, BookOpenCheck, Boxes, Building2, CalendarClock, CalendarDays, Car, ClipboardCheck, ClipboardList, Cog, CreditCard,
  FileSpreadsheet, FileText, Gauge, GitCompare, Heart, History, Inbox, Layers, LayoutDashboard, LifeBuoy, ListChecks, MessageSquare, Package, PackageCheck,
  PackageSearch, Percent, Receipt, RefreshCcw, ScrollText, Settings, ShieldCheck, ShoppingCart, Star, Store, Tags, Truck, Undo2, UserCog, Users, Wallet,
  Warehouse, Wrench, type LucideIcon,
} from "lucide-react";

import type { Role } from "@/types";

export interface NavItem { href: string; label: string; icon: LucideIcon }
export interface NavGroup { title: string; items: NavItem[] }
export interface PanelConfig { key: string; title: string; roles: Role[]; groups: NavGroup[] }

export const PANELS: Record<string, PanelConfig> = {
  customer: {
    key: "customer", title: "پنل مشتری", roles: ["customer"],
    groups: [
      { title: "", items: [{ href: "/customer", label: "داشبورد", icon: LayoutDashboard }] },
      { title: "خودروهای من", items: [
        { href: "/customer/vehicles", label: "خودروها", icon: Car },
        { href: "/customer/maintenance", label: "برنامه سرویس", icon: Gauge },
        { href: "/customer/reminders", label: "یادآورها", icon: Bell },
        { href: "/customer/service-history", label: "سوابق سرویس", icon: History },
        { href: "/customer/warranties", label: "گارانتی‌ها", icon: ShieldCheck },
      ] },
      { title: "خدمات", items: [
        { href: "/customer/workshops", label: "یافتن تعمیرگاه", icon: Building2 },
        { href: "/customer/appointments", label: "نوبت‌های من", icon: CalendarClock },
        { href: "/customer/repairs", label: "پیگیری تعمیر", icon: Wrench },
      ] },
      { title: "خرید قطعه", items: [
        { href: "/customer/marketplace", label: "بازار قطعات", icon: Store },
        { href: "/customer/cart", label: "سبد خرید", icon: ShoppingCart },
        { href: "/customer/orders", label: "سفارش‌ها", icon: Package },
      ] },
      { title: "مالی", items: [
        { href: "/customer/finance", label: "مرکز مالی", icon: BarChart3 },
        { href: "/customer/invoices", label: "فاکتورها", icon: Receipt },
        { href: "/customer/wallet", label: "کیف پول و پرداخت‌ها", icon: Wallet },
        { href: "/customer/loyalty", label: "امتیاز و معرفی", icon: BadgePercent },
      ] },
      { title: "ارتباطات", items: [
        { href: "/customer/messages", label: "پیام‌ها", icon: MessageSquare },
        { href: "/customer/notifications", label: "اعلان‌ها", icon: Bell },
        { href: "/customer/favorites", label: "علاقه‌مندی‌ها", icon: Heart },
        { href: "/customer/reviews", label: "نظرات من", icon: Star },
        { href: "/customer/support", label: "پشتیبانی", icon: LifeBuoy },
        { href: "/customer/settings", label: "پروفایل و تنظیمات", icon: Settings },
      ] },
    ],
  },
  mechanic: {
    key: "mechanic", title: "پنل تعمیرگاه", roles: ["mechanic", "workshop_owner", "workshop_staff"],
    groups: [
      { title: "", items: [{ href: "/mechanic", label: "داشبورد", icon: LayoutDashboard }] },
      { title: "نوبت‌دهی", items: [
        { href: "/mechanic/calendar", label: "تقویم", icon: CalendarDays },
        { href: "/mechanic/booking-requests", label: "درخواست‌های نوبت", icon: Inbox },
        { href: "/mechanic/appointments", label: "نوبت‌ها", icon: CalendarClock },
      ] },
      { title: "تعمیرات", items: [
        { href: "/mechanic/reception", label: "پذیرش خودرو", icon: ClipboardCheck },
        { href: "/mechanic/repairs", label: "سفارش‌های تعمیر", icon: Wrench },
        { href: "/mechanic/estimates", label: "برآوردها و بازدیدها", icon: ClipboardList },
        { href: "/mechanic/customers", label: "مشتریان و خودروها", icon: Users },
        { href: "/mechanic/invoices", label: "فاکتورها", icon: Receipt },
        { href: "/mechanic/services", label: "خدمات و نرخ دستمزد", icon: Tags },
      ] },
      { title: "تأمین قطعه", items: [
        { href: "/mechanic/marketplace", label: "بازار قطعات", icon: Store },
        { href: "/mechanic/compare", label: "مقایسه کالا", icon: GitCompare },
        { href: "/mechanic/cart", label: "سبد خرید", icon: ShoppingCart },
        { href: "/mechanic/rfqs", label: "استعلام قیمت (RFQ)", icon: PackageSearch },
        { href: "/mechanic/orders", label: "سفارش‌های خرید", icon: Package },
        { href: "/mechanic/inventory", label: "انبار تعمیرگاه", icon: Boxes },
      ] },
      { title: "کسب‌وکار", items: [
        { href: "/mechanic/financials", label: "گزارش مالی", icon: BarChart3 },
        { href: "/mechanic/wallet", label: "کیف پول و تسویه", icon: Wallet },
        { href: "/mechanic/staff", label: "کارکنان", icon: UserCog },
        { href: "/mechanic/marketing", label: "تخفیف و کمپین", icon: Percent },
        { href: "/mechanic/reviews", label: "نظرات و گارانتی", icon: Star },
        { href: "/mechanic/messages", label: "پیام‌ها", icon: MessageSquare },
        { href: "/mechanic/subscription", label: "اشتراک", icon: CreditCard },
        { href: "/mechanic/profile", label: "پروفایل و شعب", icon: Building2 },
        { href: "/mechanic/settings", label: "تنظیمات", icon: Settings },
      ] },
    ],
  },
  supplier: {
    key: "supplier", title: "پنل تأمین‌کننده", roles: ["supplier", "supplier_staff"],
    groups: [
      { title: "", items: [{ href: "/supplier", label: "داشبورد", icon: LayoutDashboard }] },
      { title: "کاتالوگ", items: [
        { href: "/supplier/products", label: "کالاها", icon: Package },
        { href: "/supplier/import", label: "ورود گروهی (اکسل)", icon: FileSpreadsheet },
        { href: "/supplier/compatibility", label: "سازگاری خودرو", icon: Car },
        { href: "/supplier/pricing", label: "قیمت‌گذاری", icon: Tags },
        { href: "/supplier/categories", label: "دسته‌ها و برندها", icon: Layers },
      ] },
      { title: "انبار", items: [
        { href: "/supplier/inventory", label: "موجودی", icon: Boxes },
        { href: "/supplier/movements", label: "گردش کالا", icon: RefreshCcw },
        { href: "/supplier/warehouses", label: "انبارها", icon: Warehouse },
      ] },
      { title: "فروش", items: [
        { href: "/supplier/orders", label: "سفارش‌ها", icon: PackageCheck },
        { href: "/supplier/shipments", label: "ارسال‌ها", icon: Truck },
        { href: "/supplier/rfqs", label: "درخواست‌های استعلام", icon: PackageSearch },
        { href: "/supplier/quotations", label: "پیشنهادهای قیمت", icon: ScrollText },
        { href: "/supplier/returns", label: "مرجوعی‌ها", icon: Undo2 },
        { href: "/supplier/warranty-claims", label: "درخواست‌های گارانتی", icon: ShieldCheck },
        { href: "/supplier/customers", label: "مشتریان", icon: Users },
      ] },
      { title: "مالی و حساب", items: [
        { href: "/supplier/invoices", label: "فاکتورها", icon: Receipt },
        { href: "/supplier/financials", label: "گزارش مالی", icon: BarChart3 },
        { href: "/supplier/settlements", label: "تسویه حساب", icon: Wallet },
        { href: "/supplier/staff", label: "کارکنان", icon: UserCog },
        { href: "/supplier/marketing", label: "تخفیف‌ها", icon: Percent },
        { href: "/supplier/messages", label: "پیام‌ها", icon: MessageSquare },
        { href: "/supplier/subscription", label: "اشتراک", icon: CreditCard },
        { href: "/supplier/profile", label: "پروفایل کسب‌وکار", icon: Building2 },
        { href: "/supplier/settings", label: "تنظیمات", icon: Settings },
      ] },
    ],
  },
  admin: {
    key: "admin", title: "پنل مدیریت", roles: ["admin", "support"],
    groups: [
      { title: "", items: [{ href: "/admin", label: "داشبورد کلان", icon: LayoutDashboard }] },
      { title: "کاربران", items: [
        { href: "/admin/users", label: "همه کاربران", icon: Users },
        { href: "/admin/customers", label: "مشتریان", icon: Users },
        { href: "/admin/mechanics", label: "مکانیک‌ها", icon: Wrench },
        { href: "/admin/workshops", label: "احراز تعمیرگاه", icon: Building2 },
        { href: "/admin/suppliers", label: "احراز تأمین‌کننده", icon: Store },
      ] },
      { title: "کاتالوگ", items: [
        { href: "/admin/vehicle-catalog", label: "کاتالوگ خودرو", icon: Car },
        { href: "/admin/maintenance-rules", label: "قواعد سرویس", icon: Gauge },
        { href: "/admin/services", label: "کاتالوگ خدمات", icon: Wrench },
        { href: "/admin/product-categories", label: "دسته‌بندی کالا", icon: Layers },
        { href: "/admin/brands", label: "برندها", icon: Tags },
        { href: "/admin/products", label: "نظارت بر کالاها", icon: Package },
        { href: "/admin/compatibility", label: "اصلاح سازگاری", icon: ListChecks },
      ] },
      { title: "نظارت", items: [
        { href: "/admin/orders", label: "سفارش‌ها", icon: PackageCheck },
        { href: "/admin/appointments", label: "نوبت‌ها", icon: CalendarClock },
        { href: "/admin/repairs", label: "سفارش‌های تعمیر", icon: ClipboardList },
        { href: "/admin/rfqs", label: "استعلام‌ها", icon: PackageSearch },
        { href: "/admin/corrections", label: "اصلاح سوابق", icon: BookOpenCheck },
      ] },
      { title: "مالی", items: [
        { href: "/admin/payments", label: "پرداخت‌ها", icon: CreditCard },
        { href: "/admin/refunds", label: "بازپرداخت‌ها", icon: Undo2 },
        { href: "/admin/commissions", label: "کارمزدها", icon: Percent },
        { href: "/admin/settlements", label: "تسویه‌ها", icon: Wallet },
        { href: "/admin/wallets", label: "کیف پول و تطبیق", icon: Wallet },
        { href: "/admin/subscriptions", label: "اشتراک‌ها", icon: BadgePercent },
      ] },
      { title: "پشتیبانی", items: [
        { href: "/admin/tickets", label: "تیکت‌ها", icon: LifeBuoy },
        { href: "/admin/disputes", label: "اختلافات", icon: ShieldCheck },
        { href: "/admin/reviews", label: "نظارت بر نظرات", icon: Star },
      ] },
      { title: "سیستم", items: [
        { href: "/admin/notifications", label: "اعلان‌ها و قالب‌ها", icon: Bell },
        { href: "/admin/sms-logs", label: "گزارش پیامک", icon: MessageSquare },
        { href: "/admin/promotions", label: "تخفیف و کمپین", icon: Percent },
        { href: "/admin/reports", label: "گزارش‌ها", icon: BarChart3 },
        { href: "/admin/audit-logs", label: "لاگ ممیزی", icon: FileText },
        { href: "/admin/settings", label: "تنظیمات سامانه", icon: Cog },
        { href: "/admin/account", label: "حساب من و تأیید دومرحله‌ای", icon: ShieldCheck },
      ] },
    ],
  },
};
