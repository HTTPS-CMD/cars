from rest_framework.permissions import SAFE_METHODS, BasePermission


class Roles:
    CUSTOMER = "customer"
    MECHANIC = "mechanic"
    WORKSHOP_OWNER = "workshop_owner"
    WORKSHOP_STAFF = "workshop_staff"
    SUPPLIER = "supplier"
    SUPPLIER_STAFF = "supplier_staff"
    ADMIN = "admin"
    SUPPORT = "support"

    CHOICES = [
        (CUSTOMER, "مشتری"),
        (MECHANIC, "مکانیک"),
        (WORKSHOP_OWNER, "مالک تعمیرگاه"),
        (WORKSHOP_STAFF, "کارمند تعمیرگاه"),
        (SUPPLIER, "تأمین‌کننده"),
        (SUPPLIER_STAFF, "کارمند تأمین‌کننده"),
        (ADMIN, "مدیر سیستم"),
        (SUPPORT, "پشتیبان"),
    ]
    WORKSHOP_ROLES = (MECHANIC, WORKSHOP_OWNER, WORKSHOP_STAFF)
    SUPPLIER_ROLES = (SUPPLIER, SUPPLIER_STAFF)
    ADMIN_ROLES = (ADMIN, SUPPORT)
    SELF_REGISTERABLE = (CUSTOMER, MECHANIC, WORKSHOP_OWNER, SUPPLIER)


def user_has_role(user, *roles) -> bool:
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser and Roles.ADMIN in roles:
        return True
    return user.has_role(*roles)


def role_permission(*roles, name=None):
    class _RolePermission(BasePermission):
        message = "شما نقش لازم برای دسترسی به این بخش را ندارید."

        def has_permission(self, request, view):
            return bool(request.user and request.user.is_authenticated and request.user.is_active_account and user_has_role(request.user, *roles))

    _RolePermission.__name__ = name or f"HasRole_{'_'.join(roles)}"
    return _RolePermission


IsCustomer = role_permission(Roles.CUSTOMER, name="IsCustomer")
IsWorkshopMember = role_permission(*Roles.WORKSHOP_ROLES, name="IsWorkshopMember")
IsSupplierMember = role_permission(*Roles.SUPPLIER_ROLES, name="IsSupplierMember")
IsAdminRole = role_permission(Roles.ADMIN, name="IsAdminRole")
IsAdminOrSupport = role_permission(Roles.ADMIN, Roles.SUPPORT, name="IsAdminOrSupport")


class IsActiveAccount(BasePermission):
    message = "حساب کاربری شما فعال نیست."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_active_account)


class ReadOnlyOrAdmin(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return user_has_role(request.user, Roles.ADMIN)
