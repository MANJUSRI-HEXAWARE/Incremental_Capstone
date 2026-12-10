"""Helpers shared by the Sprint 3 demos: sample data, a flaky refund gateway, print helpers."""
from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timedelta

from dao.i_refund_service import RefundSummary
from dao.in_memory_services import (InMemoryAttendeeService, InMemoryEventService,
                                    InMemoryTicketService, InMemoryVendorBookingService,
                                    InMemoryVendorService, InMemoryVenueService)
from dao.refund_service import RefundService
from dao.report_generator import ReportGenerator
from entity.attendee import Attendee
from entity.event import Event
from entity.general_admission_ticket import GeneralAdmissionTicket
from entity.vendor import Vendor
from entity.vendor_booking import VendorBooking
from entity.venue import Venue
from entity.vip_ticket import VipTicket
from exception.refund_processing_error import RefundProcessingError

LINE = "=" * 78


# ----------------------------------------------------------------- printing helpers
def banner(title: str) -> None:
    print()
    print(LINE)
    print(title)
    print(LINE)


def step(text: str) -> None:
    print(f"\n-- {text}")


def ok(text: str) -> None:
    print(f"   [OK]       {text}")


def rejected(text: str) -> None:
    print(f"   [REJECTED] {text}")


def show(label: str, value) -> None:
    print(f"   {label} -> {value}")


def print_refund_summary(s: RefundSummary) -> None:
    failed_ids = ", ".join(f"#{ticket_id}" for ticket_id, _ in s.failures) or "none"
    print(f"   Event             : {s.event_name} (#{s.event_id})")
    print(f"   Tickets processed : {s.total_tickets}")
    print(f"   Refunded          : {s.succeeded} (INR {s.amount_refunded:,.2f})")
    print(f"   Failed            : {s.failed} (INR {s.amount_pending:,.2f} still pending)")
    print(f"   Needed a retry    : {s.retried}")
    print(f"   Gateway calls     : {s.total_attempts}")
    print(f"   Failed tickets    : {failed_ids}")
    print("   Log (errors caught per ticket, retried, batch never aborted):")
    for line in s.log:
        print(f"     {line}")


# ----------------------------------------------------------------- fake payment gateway
class FlakyRefundGateway:
    """Pretend payment provider used for the demos (deterministic, so output is repeatable).

    ticket id divisible by 10 -> the provider ALWAYS rejects the refund
    ticket id divisible by 7  -> the provider times out on the FIRST attempt only
    """

    def __init__(self, latency: float = 0.0) -> None:
        self._latency = latency

    def __call__(self, ticket, attempt: int) -> None:
        if self._latency:
            time.sleep(self._latency)                   # simulates waiting for the network (I/O)
        tid = ticket.ticket_id
        if tid % 10 == 0:
            raise RefundProcessingError(f"Gateway permanently rejected refund for ticket #{tid}", tid)
        if tid % 7 == 0 and attempt == 1:
            raise RefundProcessingError(f"Gateway timeout while refunding ticket #{tid}", tid)


# ----------------------------------------------------------------- application context
@dataclass
class AppContext:
    venue_service: InMemoryVenueService
    event_service: InMemoryEventService
    attendee_service: InMemoryAttendeeService
    ticket_service: InMemoryTicketService
    vendor_service: InMemoryVendorService
    vendor_booking_service: InMemoryVendorBookingService
    refund_service: RefundService
    report_generator: ReportGenerator


_VENUES = [
    ("Skyline Arena", "Chennai", 5000), ("Marina Convention Centre", "Chennai", 3000),
    ("Orchid Hall", "Bengaluru", 1200), ("Tech Park Auditorium", "Bengaluru", 800),
    ("Gateway Grounds", "Mumbai", 10000), ("Harbour Pavilion", "Mumbai", 2500),
    ("Capital Expo Hall", "Delhi", 6000), ("Heritage Amphitheatre", "Hyderabad", 4000),
    ("Lakeview Gardens", "Kochi", 1500), ("Community Hall", "Coimbatore", 22),
]
_EVENTS = [   # name, venue id, date, status
    ("Rock Nation Live", 1, datetime(2026, 3, 15, 19, 0), "Completed"),
    ("Tech Summit 2026", 2, datetime(2026, 4, 20, 9, 0), "Completed"),
    ("Spring Food Festival", 3, datetime(2026, 5, 10, 11, 0), "Completed"),
    ("Jazz Under The Stars", 4, datetime(2026, 6, 18, 20, 0), "Completed"),
    ("Startup Expo", 5, datetime(2026, 8, 5, 10, 0), "Completed"),
    ("Classical Night", 6, datetime(2026, 9, 12, 18, 30), "Completed"),
    ("Winter Music Fest", 7, datetime(2026, 12, 5, 17, 0), "Scheduled"),
    ("Cultural Carnival", 8, datetime(2026, 12, 20, 16, 0), "Scheduled"),
    ("New Year Gala", 9, datetime(2026, 12, 31, 21, 0), "Scheduled"),
    ("Local Art Showcase", 10, datetime(2027, 1, 15, 15, 0), "Scheduled"),
    ("Monsoon Beats Festival", 1, datetime(2026, 10, 10, 18, 0), "Cancelled"),
    ("Developer Conference 2027", 2, datetime(2027, 2, 18, 9, 0), "Scheduled"),
]
_ATTENDEES = [
    ("Aarav", "Sharma", "aarav.sharma@example.com"), ("Diya", "Patel", "diya.patel@example.com"),
    ("Rohan", "Iyer", "rohan.iyer@example.com"), ("Ananya", "Reddy", "ananya.reddy@example.com"),
    ("Karthik", "Nair", "karthik.nair@example.com"), ("Meera", "Menon", "meera.menon@example.com"),
    ("Vikram", "Singh", "vikram.singh@example.com"), ("Priya", "Krishnan", "priya.krishnan@example.com"),
    ("Arjun", "Das", "arjun.das@example.com"), ("Sneha", "Joshi", "sneha.joshi@example.com"),
    ("Rahul", "Verma", "rahul.verma@example.com"), ("Kavya", "Rao", "kavya.rao@example.com"),
    ("Siddharth", "Gupta", "siddharth.gupta@example.com"),
    ("Lakshmi", "Narayanan", "lakshmi.narayanan@example.com"),
    ("Ishaan", "Kapoor", "ishaan.kapoor@example.com"),
]
_VENDORS = [
    ("Spice Route Catering", "Catering"), ("BrightBeam Lighting", "Lighting"),
    ("SoundWave Audio", "Sound"), ("SecureGuard Services", "Security"),
    ("StageCraft Builders", "Staging"), ("CleanSweep Crew", "Housekeeping"),
    ("SnapMoments Studio", "Photography"), ("GreenRoom Decor", "Decor"),
    ("FleetMove Transport", "Transport"), ("FirstAid Medical Team", "Medical"),
]
_BOOKINGS = [   # event id, vendor id, cost  (booking date = the event's date)
    (1, 1, 12000), (1, 3, 9000), (2, 2, 8000), (3, 1, 15000), (4, 3, 10000), (5, 5, 60000),
    (6, 7, 6000), (7, 4, 9000), (8, 8, 7000), (9, 9, 5000), (10, 6, 2500), (12, 10, 4000),
]
_CUTOFF = datetime(2026, 11, 20)      # "today" used by the sample data (same as the SQL script)


def build_context(gateway=None) -> AppContext:
    """Create all services and load the same sample data as 02_sample_data.sql."""
    venues = InMemoryVenueService()
    events = InMemoryEventService()
    attendees = InMemoryAttendeeService()
    tickets = InMemoryTicketService(events, attendees)
    vendors = InMemoryVendorService()
    bookings = InMemoryVendorBookingService(events, vendors)
    refunds = RefundService(events, tickets, gateway=gateway)

    for name, city, capacity in _VENUES:
        venues.add_venue(Venue(0, name, city, capacity))
    for name, venue_id, when, status in _EVENTS:
        events.add_event(Event(0, name, venues.get_venue_by_id(venue_id), when, 0, status))
    for first, last, email in _ATTENDEES:
        attendees.register_attendee(Attendee(0, first, last, email))
    for name, service in _VENDORS:
        vendors.add_vendor(Vendor(0, name, service))
    for event_id, vendor_id, cost in _BOOKINGS:
        bookings.book_vendor(VendorBooking(0, events.get_event_by_id(event_id),
                                           vendors.get_vendor_by_id(vendor_id), cost))

    for i in range(1, 241):                                    # 240 tickets, 20 per event
        event_id = (i % 12) + 1
        event = events.get_event_by_id(event_id)
        attendee = attendees.get_attendee_by_id((i % 15) + 1)
        bought = min(event.event_date, _CUTOFF) - timedelta(days=(i % 30) + 1)
        if i % 5 == 0:
            ticket = VipTicket(0, event, attendee, 3000 + event_id * 250, purchase_date=bought)
        else:
            ticket = GeneralAdmissionTicket(0, event, attendee, 1000 + event_id * 100, purchase_date=bought)
        tickets.add_ticket(ticket)

    for event in events.get_all_events():                      # keep tickets_sold consistent
        event.tickets_sold = sum(1 for t in tickets.get_all_tickets() if t.event is event)

    return AppContext(venues, events, attendees, tickets, vendors, bookings, refunds, ReportGenerator())