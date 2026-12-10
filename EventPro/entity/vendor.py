from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING

from entity.helpers import to_date
from exception.vendor_double_booking_error import VendorDoubleBookingError

if TYPE_CHECKING:
    from entity.vendor_booking import VendorBooking


class Vendor:
    """A service provider. Rule: a vendor cannot be booked for two events on the same date."""

    def __init__(self, vendor_id: int = 0, vendor_name: str = "", service_type: str = ""):
        self._vendor_id = vendor_id
        self._vendor_name = vendor_name
        self._service_type = service_type
        self._bookings: list[VendorBooking] = []

    # ---- getters / setters ----
    @property
    def vendor_id(self) -> int:
        return self._vendor_id

    @vendor_id.setter
    def vendor_id(self, value: int) -> None:
        self._vendor_id = value

    @property
    def vendor_name(self) -> str:
        return self._vendor_name

    @vendor_name.setter
    def vendor_name(self, value: str) -> None:
        self._vendor_name = value

    @property
    def service_type(self) -> str:
        return self._service_type

    @service_type.setter
    def service_type(self, value: str) -> None:
        self._service_type = value

    @property
    def bookings(self) -> list:
        """A COPY of the booking list."""
        return list(self._bookings)

    # ---- domain behaviour ----
    def get_conflicting_booking(self, on_date: date | datetime):
        """Return the booking that already holds this date, or None."""
        wanted = to_date(on_date)
        for booking in self._bookings:
            if booking.booking_date == wanted:
                return booking
        return None

    def is_available(self, on_date: date | datetime) -> bool:
        return self.get_conflicting_booking(on_date) is None

    def add_booking(self, booking: VendorBooking) -> None:
        """Register a booking, or raise VendorDoubleBookingError naming the conflicting event."""
        conflict = self.get_conflicting_booking(booking.booking_date)
        if conflict is not None:
            raise VendorDoubleBookingError(
                f"Vendor '{self._vendor_name}' is already booked on {booking.booking_date:%d %b %Y} "
                f"for event '{conflict.event.event_name}'; cannot book it for '{booking.event.event_name}'",
                conflict.event.event_name)
        self._bookings.append(booking)

    def __str__(self) -> str:
        return f"Vendor #{self._vendor_id}: {self._vendor_name} ({self._service_type})"