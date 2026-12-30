from django.core.management.base import BaseCommand, CommandError

from apps.accounts import mfa
from apps.accounts.models import User
from common.audit import log_action


class Command(BaseCommand):
    help = "Removes a user's two-factor authenticator and revokes their sessions (last-resort recovery when no other admin can do it)."

    def add_arguments(self, parser):
        parser.add_argument("--phone", required=True)

    def handle(self, *args, **opts):
        user = User.objects.filter(phone=opts["phone"]).first()
        if not user:
            raise CommandError("user not found")
        mfa.reset(user)
        log_action(None, "admin.mfa_reset_cli", user, {"target": user.pk})
        self.stdout.write(f"2FA reset for {user.phone}; they must enrol again at next login.")
