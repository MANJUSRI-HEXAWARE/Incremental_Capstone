from __future__ import annotations

from abc import ABC, abstractmethod

from entity.vendor_booking import VendorBooking


class IVendorBookingService(ABC):
    """Contract for vendor bookings."""

    @abstractmethod
    def get_vendor_booking_by_id(self, vendor_booking_id: int) -> VendorBooking | None:
        """Return the booking, or None if it does not exist."""

    @abstractmethod
    def get_all_vendor_bookings(self) -> list[VendorBooking]:
        """Return every booking."""

    @abstractmethod
    def add_vendor_booking(self, vendor_booking_data: VendorBooking) -> VendorBooking:
        """Save a booking record WITHOUT confirming it on the vendor's calendar."""

    @abstractmethod
    def update_vendor_booking(self, vendor_booking_data: VendorBooking) -> bool:
        """Save changes. True if the booking existed, False otherwise."""

    @abstractmethod
    def delete_vendor_booking(self, vendor_booking_id: int) -> bool:
        """Delete a booking. True if it existed, False otherwise."""

    # ---- domain operation ----
    @abstractmethod
    def book_vendor(self, vendor_booking_data: VendorBooking) -> VendorBooking:
        """Confirm a booking on the shared vendor calendar and save it
        (raises VendorDoubleBookingError / EventNotFoundError)."""