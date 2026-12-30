from functools import cached_property

from rest_framework.exceptions import PermissionDenied

from .permissions import Roles


class WorkshopContextMixin:
    """Resolves the acting user's workshop (X-Workshop-Id header selects one when the user belongs to several)."""

    workshop_permission: str | dict | None = None

    @cached_property
    def workshop(self):
        from apps.workshops.services import get_user_workshop, require_workshop_perm

        user = self.request.user
        if not user.has_role(*Roles.WORKSHOP_ROLES):
            raise PermissionDenied("این بخش مخصوص تعمیرگاه‌ها است.")
        ws = get_user_workshop(user, self.request.headers.get("X-Workshop-Id"))
        if ws is None:
            raise PermissionDenied("تعمیرگاهی برای حساب شما ثبت نشده است.")
        perm = self.workshop_permission
        if isinstance(perm, dict):
            perm = perm.get(getattr(self, "action", None) or self.request.method.lower(), perm.get("*"))
        if perm:
            require_workshop_perm(user, ws, perm)
        return ws


class SupplierContextMixin:
    supplier_permission: str | dict | None = None

    @cached_property
    def supplier(self):
        from apps.suppliers.services import get_user_supplier, require_supplier_perm

        user = self.request.user
        if not user.has_role(*Roles.SUPPLIER_ROLES):
            raise PermissionDenied("این بخش مخصوص تأمین‌کنندگان است.")
        sp = get_user_supplier(user, self.request.headers.get("X-Supplier-Id"))
        if sp is None:
            raise PermissionDenied("حساب تأمین‌کننده‌ای برای شما ثبت نشده است.")
        perm = self.supplier_permission
        if isinstance(perm, dict):
            perm = perm.get(getattr(self, "action", None) or self.request.method.lower(), perm.get("*"))
        if perm:
            require_supplier_perm(user, sp, perm)
        return sp
