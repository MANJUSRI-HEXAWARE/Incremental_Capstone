from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation


def to_decimal(value, field_name: str = "value") -> Decimal:
    """Convert int / float / str / Decimal to a Decimal with 2 decimal places.

    Raises ValueError if the value is not a valid finite number.
    """
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be a number, got {value!r}")
    try:
        amount = Decimal(str(value))
        if not amount.is_finite():
            raise ValueError
        return amount.quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError(f"{field_name} must be a valid number, got {value!r}") from None


def to_date(value) -> date:
    """Return a plain date from a date or a datetime (time part is dropped)."""
    if isinstance(value, datetime):      # datetime must be checked first: it is a subclass of date
        return value.date()
    if isinstance(value, date):
        return value
    raise ValueError(f"Expected a date or datetime, got {value!r}")