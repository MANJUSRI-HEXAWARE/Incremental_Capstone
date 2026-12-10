from datetime import datetime
from decimal import Decimal

import pytest

from dao.report_generator import ReportGenerator
from entity.event import Event
from entity.general_admission_ticket import GeneralAdmissionTicket
from entity.vendor import Vendor
from entity.vendor_booking import VendorBooking
from entity.venue import Venue
from tests.factories import make_attendee, make_event

REPORTS = ReportGenerator()


# ------------------------------------------------------------------ TC08
def test_tc08_near_capacity_below_on_and_above_the_threshold():
    hall = Venue(1, "Boundary Hall", "Test", 100)
    when = datetime(2035, 1, 1)
    events = [Event(1, "Below", hall, when, 79), Event(2, "On", hall, when, 80),
              Event(3, "Above", hall, when, 81)]
    result = REPORTS.get_venues_near_capacity(events, 80)
    assert [event.event_name for event, _ in result] == ["Above"]    # "On" is NOT above 80%


def test_tc08_empty_inputs_return_empty_results():
    assert REPORTS.get_venues_near_capacity([], 80) == []
    assert REPORTS.get_top_grossing_events([], 3) == []
    assert REPORTS.get_top_grossing_events([GeneralAdmissionTicket(1, make_event(), make_attendee(), 10)], 0) == []


def test_tc08_threshold_outside_0_to_100_is_rejected():
    with pytest.raises(ValueError, match="between 0 and 100"):
        REPORTS.get_venues_near_capacity([], 150)


def test_tc08_top_grossing_returns_only_the_top_n_in_order():
    a, b, c = make_event(event_id=1), make_event(event_id=2), make_event(event_id=3)
    buyer = make_attendee()
    tickets = [GeneralAdmissionTicket(1, a, buyer, 100), GeneralAdmissionTicket(2, a, buyer, 200),
               GeneralAdmissionTicket(3, b, buyer, 500), GeneralAdmissionTicket(4, c, buyer, 50)]
    result = REPORTS.get_top_grossing_events(tickets, 2)
    assert [(event.event_id, total) for event, total in result] == [(2, Decimal("500.00")), (1, Decimal("300.00"))]


def test_refunded_tickets_are_not_counted_as_sales():
    event = make_event()
    buyer = make_attendee()
    kept = GeneralAdmissionTicket(1, event, buyer, 100)
    refunded = GeneralAdmissionTicket(2, event, buyer, 900)
    refunded.refund()
    result = REPORTS.get_top_grossing_events([kept, refunded], 1)
    assert result[0][1] == Decimal("100.00")


# ------------------------------------------------------------------ TC09
def test_tc09_profit_is_revenue_minus_vendor_cost_and_may_be_negative():
    a, b = make_event(event_id=1, name="A"), make_event(event_id=2, name="B")
    buyer = make_attendee()
    vendor = Vendor(1, "Caterer", "Catering")
    tickets = [GeneralAdmissionTicket(1, a, buyer, 400), GeneralAdmissionTicket(2, a, buyer, 600),
               GeneralAdmissionTicket(3, b, buyer, 800)]
    bookings = [VendorBooking(1, a, vendor, 1500), VendorBooking(2, b, vendor, 300)]
    rows = REPORTS.get_event_profitability([a, b], tickets, bookings)
    assert [row.event.event_id for row in rows] == [2, 1]                # best first
    assert rows[0].profit == Decimal("500.00")
    assert rows[1].profit == Decimal("-500.00")                          # the loss-making event
    assert rows[1].ticket_revenue - rows[1].vendor_cost == rows[1].profit


def test_tc09_vendor_utilization_is_sorted_descending():
    busy, quiet = Vendor(1, "Busy", "Sound"), Vendor(2, "Quiet", "Lights")
    a, b = make_event(event_id=1), make_event(event_id=2)
    bookings = [VendorBooking(1, a, quiet, 10), VendorBooking(2, a, busy, 10), VendorBooking(3, b, busy, 10)]
    assert [(v.vendor_name, n) for v, n in REPORTS.get_vendor_utilization(bookings)] == [("Busy", 2), ("Quiet", 1)]


def test_monthly_sales_group_by_purchase_month():
    event, buyer = make_event(), make_attendee()
    tickets = [GeneralAdmissionTicket(1, event, buyer, 10, purchase_date=datetime(2026, 3, 5)),
               GeneralAdmissionTicket(2, event, buyer, 10, purchase_date=datetime(2026, 3, 20)),
               GeneralAdmissionTicket(3, event, buyer, 10, purchase_date=datetime(2026, 4, 1))]
    assert REPORTS.get_monthly_ticket_sales(tickets) == [("2026-03", 2), ("2026-04", 1)]


def test_repeat_attendees_count_distinct_events_only():
    e1, e2, e3 = make_event(event_id=1), make_event(event_id=2), make_event(event_id=3)
    fan, casual = make_attendee(1), make_attendee(2)
    tickets = [GeneralAdmissionTicket(1, e1, fan, 10), GeneralAdmissionTicket(2, e1, fan, 10),   # same event twice
               GeneralAdmissionTicket(3, e2, fan, 10), GeneralAdmissionTicket(4, e3, fan, 10),
               GeneralAdmissionTicket(5, e1, casual, 10)]
    result = REPORTS.get_repeat_attendees(tickets, 2)
    assert [(person.attendee_id, count) for person, count in result] == [(1, 3)]