"""
Money representation
--------------------
All monetary amounts in CARS are stored as integers in **Toman** (IRT) using
`BigIntegerField`. Toman has no fractional unit in practice, so integers are exact.
Payment gateways in Iran operate in **Rial**; conversion happens only at the
gateway adapter boundary with `toman_to_rial` / `rial_to_toman`.
Percentages (tax, commission, discounts) are stored as basis points (1% = 100 bp)
to avoid floating point arithmetic.
"""
from django.db import models


def MoneyField(**kwargs):  # noqa: N802 - field factory
    kwargs.setdefault("default", 0)
    return models.BigIntegerField(**kwargs)


def toman_to_rial(amount: int) -> int:
    return int(amount) * 10


def rial_to_toman(amount: int) -> int:
    return int(amount) // 10


def apply_bp(amount: int, basis_points: int) -> int:
    """Return `amount * bp / 10000` rounded half-up to the nearest Toman."""
    return (int(amount) * int(basis_points) + 5000) // 10000


def percent_to_bp(percent: float | int) -> int:
    return int(round(float(percent) * 100))
