from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from dao.attendee_service import AttendeeService
from dao.db_refund_service import DbRefundService
from dao.ticket_service import TicketService
from dao.vendor_booking_service import VendorBookingService
from dao.venue_service import VenueService
from entity.general_admission_ticket import GeneralAdmissionTicket
from entity.attendee import Attendee
from entity.vendor import Vendor
from entity.vendor_booking import VendorBooking
from entity.venue import Venue
from exception.database_operation_error import DatabaseOperationError
from exception.duplicate_attendee_error import DuplicateAttendeeError
from exception.vendor_double_booking_error import VendorDoubleBookingError
from exception.venue_capacity_exceeded_error import VenueCapacityExceededError
from tests.factories import make_attendee, make_event


def ticket_service_with(event, attendee, db):
    events, attendees = MagicMock(), MagicMock()
    events.get_event_by_id.return_value = event
    attendees.get_attendee_by_id.return_value = attendee
    return TicketService(events, attendees, db)


# ------------------------------------------------------------------ TC10
def test_tc10_sell_ticket_is_saved_exactly_once_without_a_real_database():
    event, attendee = make_event(capacity=5), make_attendee()
    db = MagicMock()
    db.execute.return_value = 1            # the seat reservation touched 1 row
    db.insert.return_value = 501           # the new ticket id
    service = ticket_service_with(event, attendee, db)

    saved = service.purchase_ticket(GeneralAdmissionTicket(0, event, attendee, 250))

    assert db.insert.call_count == 1       # saved once
    assert saved.ticket_id == 501
    assert event.tickets_sold == 1
    db.transaction.assert_called_once()    # reservation + insert ran in one transaction


def test_sold_out_event_is_rejected_before_anything_is_saved():
    event, attendee = make_event(capacity=1), make_attendee()
    event.tickets_sold = 1
    db = MagicMock()
    service = ticket_service_with(event, attendee, db)
    with pytest.raises(VenueCapacityExceededError, match="sold out"):
        service.purchase_ticket(GeneralAdmissionTicket(0, event, attendee, 250))
    db.insert.assert_not_called()


def test_database_guard_rejects_when_another_buyer_took_the_last_seat():
    event, attendee = make_event(capacity=5), make_attendee()
    db = MagicMock()
    db.execute.return_value = 0            # the atomic UPDATE found no free seat
    service = ticket_service_with(event, attendee, db)
    with pytest.raises(VenueCapacityExceededError):
        service.purchase_ticket(GeneralAdmissionTicket(0, event, attendee, 250))
    db.insert.assert_not_called()


def test_tickets_can_only_be_sold_for_scheduled_events():
    event, attendee = make_event(), make_attendee()
    event.status = "Cancelled"
    service = ticket_service_with(event, attendee, MagicMock())
    with pytest.raises(ValueError, match="Scheduled"):
        service.purchase_ticket(GeneralAdmissionTicket(0, event, attendee, 250))


# ------------------------------------------------------------------ attendees
def test_duplicate_email_is_found_before_any_insert():
    db = MagicMock()
    db.fetch_one.return_value = (1,)       # "an attendee with this email exists"
    with pytest.raises(DuplicateAttendeeError, match="already registered"):
        AttendeeService(db).register_attendee(Attendee(0, "A", "B", "a@b.com"))
    db.insert.assert_not_called()


def test_unique_key_violation_from_the_database_becomes_duplicate_attendee_error():
    db = MagicMock()
    db.fetch_one.return_value = None
    db.insert.side_effect = DatabaseOperationError("duplicate key", error_number=2627)
    with pytest.raises(DuplicateAttendeeError) as info:
        AttendeeService(db).register_attendee(Attendee(0, "A", "B", "a@b.com"))
    assert isinstance(info.value.__cause__, DatabaseOperationError)     # the original cause is kept


# ------------------------------------------------------------------ venues
def test_blank_venue_name_is_rejected_before_the_database():
    db = MagicMock()
    with pytest.raises(ValueError, match="name"):
        VenueService(db).add_venue(Venue(0, "  ", "Chennai", 100))
    db.insert.assert_not_called()


def test_valid_venue_gets_its_generated_id():
    db = MagicMock()
    db.insert.return_value = 7
    saved = VenueService(db).add_venue(Venue(0, "Hall", "Chennai", 100))
    assert saved.venue_id == 7
    db.insert.assert_called_once()


def test_deleting_a_venue_in_use_gives_a_friendly_database_error():
    db = MagicMock()
    db.execute.side_effect = DatabaseOperationError("FK conflict", error_number=547)
    with pytest.raises(DatabaseOperationError, match="still refer"):
        VenueService(db).delete_venue(1)


# ------------------------------------------------------------------ vendor bookings
def booking_service_with(event, vendor, db):
    events, vendors = MagicMock(), MagicMock()
    events.get_event_by_id.return_value = event
    vendors.get_vendor_by_id.return_value = vendor
    return VendorBookingService(events, vendors, db)


def test_vendor_double_booking_is_rejected_and_shows_the_conflicting_event():
    event, vendor, db = make_event(event_id=5, name="Gala"), Vendor(2, "Lights", "Lighting"), MagicMock()
    db.fetch_one.return_value = ("Winter Fest",)
    service = booking_service_with(event, vendor, db)
    with pytest.raises(VendorDoubleBookingError) as info:
        service.book_vendor(VendorBooking(0, event, vendor, 1000))
    assert info.value.conflicting_event == "Winter Fest"
    db.insert.assert_not_called()


def test_free_vendor_is_booked_and_confirmed():
    event, vendor, db = make_event(event_id=5, name="Gala"), Vendor(2, "Lights", "Lighting"), MagicMock()
    db.fetch_one.return_value = None
    db.insert.return_value = 9
    saved = booking_service_with(event, vendor, db).book_vendor(VendorBooking(0, event, vendor, 1000))
    assert saved.booking_id == 9 and saved.is_confirmed


# ------------------------------------------------------------------ bulk refund on the database service
def cancelled_event_with_tickets(count):
    event, attendee = make_event(capacity=50), make_attendee()
    event.status = "Cancelled"
    return event, [GeneralAdmissionTicket(i, event, attendee, 100) for i in range(1, count + 1)]


def test_database_bulk_refund_saves_every_refund():
    event, tickets = cancelled_event_with_tickets(3)
    events, ticket_service = MagicMock(), MagicMock()
    events.get_event_by_id.return_value = event
    ticket_service.get_all_tickets.return_value = tickets
    ticket_service.refund_ticket.return_value = Decimal("100.00")
    summary = DbRefundService(events, ticket_service).process_bulk_refund(event.event_id)
    assert summary.succeeded == 3 and ticket_service.refund_ticket.call_count == 3
    assert summary.amount_refunded == Decimal("300.00")


def test_database_bulk_refund_wraps_low_level_errors_and_does_not_abort():
    event, tickets = cancelled_event_with_tickets(3)
    events, ticket_service = MagicMock(), MagicMock()
    events.get_event_by_id.return_value = event
    ticket_service.get_all_tickets.return_value = tickets
    ticket_service.refund_ticket.side_effect = ValueError("already refunded")
    summary = DbRefundService(events, ticket_service).process_bulk_refund(event.event_id)
    assert summary.failed == 3 and summary.total_attempts == 6          # 3 tickets x 2 attempts
    assert "already refunded" in summary.failures[0][1]