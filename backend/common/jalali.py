import jdatetime
from django.utils import timezone


def to_jalali(dt) -> str:
    if dt is None:
        return ""
    if hasattr(dt, "hour"):
        dt = timezone.localtime(dt) if timezone.is_aware(dt) else dt
        return jdatetime.datetime.fromgregorian(datetime=dt).strftime("%Y/%m/%d %H:%M")
    return jdatetime.date.fromgregorian(date=dt).strftime("%Y/%m/%d")


def format_toman(amount: int) -> str:
    return f"{int(amount):,} تومان"
