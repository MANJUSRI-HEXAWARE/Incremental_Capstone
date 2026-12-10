from __future__ import annotations

from datetime import date

from dao.database_context import DatabaseContext
from dao.i_event_service import IEventService
from dao.i_vendor_booking_service import IVendorBookingService
from dao.i_vendor_service import IVendorService
from entity.event import Event
from entity.vendor_booking import VendorBooking
from exception.vendor_double_booking_error import VendorDoubleBookingError

# WITH (UPDLOCK, HOLDLOCK) locks the checked rows until the transaction ends,
# so two people cannot book the same vendor/date at the same moment.
_CONFLICT_SQL = (
    "SELECT TOP 1 e.EventName FROM VendorBooking AS vb WITH (UPDLOCK, HOLDLOCK) "
    "JOIN Event e ON e.EventID = vb.EventID "
    "WHERE vb.VendorID = ? AND vb.BookingDate = ? AND vb.BookingID <> ?")


class VendorBookingService(IVendorBookingService):
    connection = None

    _SELECT = "SELECT BookingID, EventID, VendorID, BookingDate, Cost FROM VendorBooking"

    def __init__(self, event_service: IEventService, vendor_service: IVendorService,
                 context: DatabaseContext | None = None) -> None:
        self._events = event_service
        self._vendors = vendor_service
        self._db = context if context is not None else DatabaseContext()
        VendorBookingService.connection = self._db.connection

    def _resolve(self, booking: VendorBooking):
        if booking.event is None or booking.vendor is None:
            raise ValueError("A booking needs both an event and a vendor")
        event = self._events.get_event_by_id(booking.event.event_id)       # EventNotFoundError
        vendor = self._vendors.get_vendor_by_id(booking.vendor.vendor_id)
        if vendor is None:
            raise ValueError(f"Vendor #{booking.vendor.vendor_id} not found")
        booking.event = event
        booking.vendor = vendor
        return event, vendor

    def _ensure_free(self, booking: VendorBooking, on_date: date) -> None:
        row = self._db.fetch_one(_CONFLICT_SQL,
                                 (booking.vendor.vendor_id, on_date, booking.booking_id or 0))
        if row is not None:
            raise VendorDoubleBookingError(
                f"Vendor '{booking.vendor.vendor_name}' is already booked on {on_date:%d %b %Y} "
                f"for event '{row[0]}'; cannot book it for '{booking.event.event_name}'", row[0])

    def _save_new(self, booking: VendorBooking) -> VendorBooking:
        on_date = booking.booking_date
        with self._db.transaction():
            self._ensure_free(booking, on_date)
            booking.booking_id = self._db.insert(
                "INSERT INTO VendorBooking (EventID, VendorID, BookingDate, Cost) "
                "OUTPUT INSERTED.BookingID VALUES (?, ?, ?, ?)",
                (booking.event.event_id, booking.vendor.vendor_id, on_date, booking.cost))
        return booking

    def get_vendor_booking_by_id(self, vendor_booking_id: int) -> VendorBooking | None:
        row = self._db.fetch_one(self._SELECT + " WHERE BookingID = ?", (vendor_booking_id,))
        if row is None:
            return None
        return VendorBooking(row[0], self._events.get_event_by_id(row[1]),
                             self._vendors.get_vendor_by_id(row[2]), row[4], booking_date=row[3])

    def get_all_vendor_bookings(self) -> list[VendorBooking]:
        events = {e.event_id: e for e in self._events.get_all_events()}
        vendors = {v.vendor_id: v for v in self._vendors.get_all_vendors()}   # shared objects
        rows = self._db.fetch_all(self._SELECT + " ORDER BY BookingID")
        return [VendorBooking(r[0], events[r[1]], vendors[r[2]], r[4], booking_date=r[3]) for r in rows]

    def add_vendor_booking(self, vendor_booking_data: VendorBooking) -> VendorBooking:
        """Saves a booking. The same-date rule protects the data, so it is checked here too."""
        self._resolve(vendor_booking_data)
        return self._save_new(vendor_booking_data)

    def update_vendor_booking(self, vendor_booking_data: VendorBooking) -> bool:
        booking = vendor_booking_data
        self._resolve(booking)
        with self._db.transaction():
            self._ensure_free(booking, booking.booking_date)
            changed = self._db.execute(
                "UPDATE VendorBooking SET EventID = ?, VendorID = ?, BookingDate = ?, Cost = ? "
                "WHERE BookingID = ?",
                (booking.event.event_id, booking.vendor.vendor_id, booking.booking_date,
                 booking.cost, booking.booking_id))
        return changed > 0

    def delete_vendor_booking(self, vendor_booking_id: int) -> bool:
        return self._db.execute("DELETE FROM VendorBooking WHERE BookingID = ?",
                                (vendor_booking_id,)) > 0

    # ---- domain operation ----
    def book_vendor(self, vendor_booking_data: VendorBooking) -> VendorBooking:
        booking = vendor_booking_data
        event, _ = self._resolve(booking)
        if event.status == Event.CANCELLED:
            raise ValueError(f"Cannot book vendors for cancelled event '{event.event_name}'")
        self._save_new(booking)
        booking.confirm()                         # marks the booking confirmed
        return booking