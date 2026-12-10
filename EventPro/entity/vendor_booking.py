from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from entity.helpers import to_date, to_decimal
from entity.money import Money

if TYPE_CHECKING:
    from entity.event import Event
    from entity.vendor import Vendor


class VendorBooking:
    """A booking of a Vendor for an Event (composition: HAS-A Event and HAS-A Vendor).

    Rule: cost must be non-negative.
    booking_date = the day the vendor works. If not given, it is the event's date.
    """

    def __init__(self, booking_id: int = 0, event: Event | None = None, vendor: Vendor | None = None,
                 cost=0, booking_date: date | datetime | None = None):
        self._booking_id = booking_id
        self._event = event
        self._vendor = vendor
        self._cost = Decimal("0.00")
        self._booking_date: date | None = None
        self._confirmed = False
        self.cost = cost                              # validated by the setter
        if booking_date is not None:
            self.booking_date = booking_date

    # ---- getters / setters ----
    @property
    def booking_id(self) -> int:
        return self._booking_id

    @booking_id.setter
    def booking_id(self, value: int) -> None:
        self._booking_id = value

    @property
    def event(self) -> Event | None:
        return self._event

    @event.setter
    def event(self, value: Event | None) -> None:
        self._event = value

    @property
    def vendor(self) -> Vendor | None:
        return self._vendor

    @vendor.setter
    def vendor(self, value: Vendor | None) -> None:
        self._vendor = value

    @property
    def cost(self) -> Decimal:
        return self._cost

    @cost.setter
    def cost(self, value) -> None:
        amount = to_decimal(value, "Booking cost")
        if amount < 0:
            raise ValueError(f"Booking cost cannot be negative (got {amount})")
        self._cost = amount

    @property
    def cost_as_money(self) -> Money:
        return Money(self._cost)

    @property
    def booking_date(self) -> date | None:
        if self._booking_date is not None:
            return self._booking_date
        if self._event is not None:
            return self._event.event_date.date()      # default: the event's own date
        return None

    @booking_date.setter
    def booking_date(self, value: date | datetime) -> None:
        self._booking_date = to_date(value)

    @property
    def is_confirmed(self) -> bool:
        return self._confirmed

    # ---- domain behaviour ----
    def confirm(self) -> None:
        """Confirm the booking. Raises VendorDoubleBookingError if the vendor already
        works another event on the same date."""
        if self._event is None or self._vendor is None:
            raise ValueError("A booking needs both an event and a vendor before it can be confirmed")
        if self._confirmed:
            return
        self._vendor.add_booking(self)                # the vendor enforces the same-date rule
        self._confirmed = True

    def __str__(self) -> str:
        event_name = self._event.event_name if self._event else "(no event)"
        vendor_name = self._vendor.vendor_name if self._vendor else "(no vendor)"
        state = "confirmed" if self._confirmed else "pending"
        return f"Booking #{self._booking_id}: {vendor_name} for '{event_name}' | {self.cost_as_money} | {state}"