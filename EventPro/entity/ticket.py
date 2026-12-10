from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from entity.helpers import to_decimal
from entity.money import Money
from exception.invalid_ticket_price_error import InvalidTicketPriceError

if TYPE_CHECKING:
    from entity.attendee import Attendee
    from entity.event import Event


class Ticket(ABC):
    """Abstract base class for all tickets.

    A Ticket HAS-A Event and HAS-A Attendee (composition).
    Rule: price must be non-negative (InvalidTicketPriceError otherwise).
    Subclasses MUST implement issue() and ticket_type, which is what enables polymorphism.
    """

    def __init__(self, ticket_id: int = 0, event: Event | None = None,
                 attendee: Attendee | None = None, price=0,
                 purchase_date: datetime | None = None):
        self._ticket_id = ticket_id
        self._event = event
        self._attendee = attendee
        self._price = Decimal("0.00")
        self._purchase_date = datetime.now()
        self._refunded = False
        self.price = price                                   # validated by the setter
        self.purchase_date = purchase_date if purchase_date is not None else datetime.now()

    # ---- getters / setters ----
    @property
    def ticket_id(self) -> int:
        return self._ticket_id

    @ticket_id.setter
    def ticket_id(self, value: int) -> None:
        self._ticket_id = value

    @property
    def event(self) -> Event | None:
        return self._event

    @event.setter
    def event(self, value: Event | None) -> None:
        self._event = value

    @property
    def attendee(self) -> Attendee | None:
        return self._attendee

    @attendee.setter
    def attendee(self, value: Attendee | None) -> None:
        self._attendee = value

    @property
    def price(self) -> Decimal:
        return self._price

    @price.setter
    def price(self, value) -> None:
        amount = to_decimal(value, "Ticket price")
        if amount < 0:
            raise InvalidTicketPriceError(f"Ticket price cannot be negative (got {amount})", amount)
        self._price = amount

    @property
    def purchase_date(self) -> datetime:
        return self._purchase_date

    @purchase_date.setter
    def purchase_date(self, value: datetime) -> None:
        if not isinstance(value, datetime):
            raise ValueError("purchase_date must be a datetime")
        self._purchase_date = value

    @property
    def price_as_money(self) -> Money:
        """The price as an immutable Money value object."""
        return Money(self._price)

    @property
    def is_refunded(self) -> bool:
        return self._refunded

    # ---- abstract part: every subtype must provide these ----
    @property
    @abstractmethod
    def ticket_type(self) -> str:
        """Text stored in the Ticket.TicketType column."""

    @abstractmethod
    def issue(self) -> str:
        """Return the text of the issued ticket (each subtype formats it differently)."""

    # ---- shared behaviour ----
    def refund(self) -> Decimal:
        """Mark the ticket refunded and return the refunded amount."""
        if self._refunded:
            raise ValueError(f"Ticket #{self._ticket_id} has already been refunded")
        self._refunded = True
        return self._price

    # ---- helpers for subclasses ----
    def _event_name(self) -> str:
        return self._event.event_name if self._event is not None else "(no event)"

    def _attendee_name(self) -> str:
        if self._attendee is None:
            return "(no attendee)"
        return f"{self._attendee.first_name} {self._attendee.last_name}"

    def __str__(self) -> str:
        return self.issue()