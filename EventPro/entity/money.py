from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Money:
    """Immutable value object: an amount of money with a currency.

    frozen=True means that once created, amount/currency can never be changed.
    """
    amount: Decimal
    currency: str = "INR"

    def __post_init__(self):
        if self.amount < 0:
            raise ValueError("Money amount cannot be negative")

    def __str__(self) -> str:
        return f"{self.currency} {self.amount:,.2f}"