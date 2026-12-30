import getpass
import os

from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User
from common.permissions import Roles
from common.validators import normalize_phone


class Command(BaseCommand):
    help = "Securely create the initial platform administrator (no default production credentials)."

    def add_arguments(self, parser):
        parser.add_argument("--phone", help="Administrator mobile number")
        parser.add_argument("--first-name", default="مدیر")
        parser.add_argument("--last-name", default="سیستم")
        parser.add_argument("--password-env", default="CARS_ADMIN_PASSWORD", help="Environment variable that holds the password")

    def handle(self, *args, **opts):
        phone = opts["phone"] or input("شماره موبایل مدیر: ")
        phone = normalize_phone(phone)
        password = os.environ.get(opts["password_env"]) or getpass.getpass("رمز عبور (حداقل ۱۲ کاراکتر): ")
        if len(password) < 12:
            raise CommandError("رمز عبور مدیر باید حداقل ۱۲ کاراکتر باشد.")
        if User.objects.filter(phone=phone).exists():
            user = User.objects.get(phone=phone)
            user.add_role(Roles.ADMIN)
            user.is_staff = True
            user.save(update_fields=["is_staff"])
            self.stdout.write(self.style.WARNING("کاربر وجود داشت؛ نقش مدیر اضافه شد."))
            return
        User.objects.create_superuser(phone=phone, password=password, first_name=opts["first_name"], last_name=opts["last_name"])
        self.stdout.write(self.style.SUCCESS(f"مدیر سیستم با شماره {phone} ایجاد شد."))
