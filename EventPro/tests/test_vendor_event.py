from datetime import datetime

import pytest

from entity.vendor import Vendor
from entity.vendor_booking import VendorBooking
from exception.event_cancellation_error import EventCancellationError
from exception.vendor_double_booking_error import VendorDoubleBookingError
from tests.factories import make_event


# ------------------------------------------------------------------ TC03
def test_tc03_same_vendor_same_date_is_rejected_and_names_conflict():
    caterer = Vendor(1, "Spice Route", "Catering")
    gala = make_event(event_id=1, name="New Year Gala", when=datetime(2035, 12, 31, 21, 0))
    expo = make_event(event_id=2, name="Startup Expo", when=datetime(2035, 12, 31, 10, 0))
    VendorBooking(1, gala, caterer, 1000).confirm()
    with pytest.raises(VendorDoubleBookingError, match="already booked") as info:
        VendorBooking(2, expo, caterer, 1000).confirm()
    assert info.value.conflicting_event == "New Year Gala"


def test_tc03_same_vendor_different_date_is_accepted():
    caterer = Vendor(1, "Spice Route", "Catering")
    first = make_event(event_id=1, when=datetime(2035, 12, 31, 21, 0))
    second = make_event(event_id=2, when=datetime(2036, 1, 1, 21, 0))
    VendorBooking(1, first, caterer, 1000).confirm()
    VendorBooking(2, second, caterer, 1000).confirm()
    assert len(caterer.bookings) == 2


def test_tc03_different_vendors_same_date_are_accepted():
    event_a = make_event(event_id=1, when=datetime(2035, 5, 5, 10, 0))
    event_b = make_event(event_id=2, when=datetime(2035, 5, 5, 18, 0))
    VendorBooking(1, event_a, Vendor(1, "A", "Sound"), 500).confirm()
    VendorBooking(2, event_b, Vendor(2, "B", "Sound"), 500).confirm()


# ------------------------------------------------------------------ TC04
def test_tc04_cancel_past_event_raises_with_status():
    event = make_event(when=datetime(2020, 1, 1, 18, 0))
    with pytest.raises(EventCancellationError, match="already occurred") as info:
        event.cancel(now=datetime(2026, 1, 1))
    assert info.value.current_status == "Scheduled"


def test_tc04_cancel_twice_raises_with_cancelled_status():
    event = make_event()
    event.cancel(now=datetime(2030, 1, 1))
    assert event.status == "Cancelled"
    with pytest.raises(EventCancellationError, match="already cancelled") as info:
        event.cancel(now=datetime(2030, 1, 1))
    assert info.value.current_status == "Cancelled"


def test_tc04_cancel_completed_event_raises():
    event = make_event()
    event.status = "Completed"
    with pytest.raises(EventCancellationError, match="already occurred") as info:
        event.cancel(now=datetime(2030, 1, 1))
    assert info.value.current_status == "Completed"


def test_tc04_cancel_future_event_is_accepted():
    event = make_event(when=datetime(2035, 1, 1, 18, 0))
    event.cancel(now=datetime(2030, 1, 1))
    assert event.status == "Cancelled"