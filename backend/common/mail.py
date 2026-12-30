"""E-mail backend that reads its SMTP settings from the admin panel (falling back to the environment)."""
from django.core.mail.backends.console import EmailBackend as ConsoleBackend
from django.core.mail.backends.smtp import EmailBackend as SMTPBackend

from common.runtime_config import rc


class RuntimeEmailBackend(SMTPBackend):
    """SMTP when a host is configured; otherwise mails are only written to the server log."""

    def __new__(cls, *args, **kwargs):
        if not rc("email_host"):
            return ConsoleBackend(*args, **kwargs)
        return super().__new__(cls)

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("host", rc("email_host"))
        kwargs.setdefault("port", int(rc("email_port") or 587))
        kwargs.setdefault("username", rc("email_host_user") or None)
        kwargs.setdefault("password", rc("email_host_password") or None)
        kwargs.setdefault("use_tls", bool(rc("email_use_tls")))
        super().__init__(*args, **kwargs)
