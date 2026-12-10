"""EventPro console application (menu-driven, runs on SQL Server).

Run from the project root:   python -m main.main_module
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation

from dao.attendee_service import AttendeeService
from dao.database_context import DatabaseContext
from dao.db_refund_service import DbRefundService
from dao.event_service import EventService
from dao.i_attendee_service import IAttendeeService
from dao.i_event_service import IEventService
from dao.i_ticket_service import ITicketService
from dao.i_vendor_booking_service import IVendorBookingService
from dao.i_vendor_service import IVendorService
from dao.i_venue_service import IVenueService
from dao.report_generator import ReportGenerator
from dao.ticket_service import TicketService
from dao.vendor_booking_service import VendorBookingService
from dao.vendor_service import VendorService
from dao.venue_service import VenueService
from entity.attendee import Attendee
from entity.event import Event
from entity.general_admission_ticket import GeneralAdmissionTicket
from entity.vendor import Vendor
from entity.vendor_booking import VendorBooking
from entity.venue import Venue
from entity.vip_ticket import VipTicket
from exception.database_operation_error import DatabaseOperationError
from exception.duplicate_attendee_error import DuplicateAttendeeError
from exception.event_cancellation_error import EventCancellationError
from exception.event_not_found_error import EventNotFoundError
from exception.invalid_ticket_price_error import InvalidTicketPriceError
from exception.refund_processing_error import RefundProcessingError
from exception.vendor_double_booking_error import VendorDoubleBookingError
from exception.venue_capacity_exceeded_error import VenueCapacityExceededError
from main import concurrency_demo
from main.demo_support import FlakyRefundGateway, print_refund_summary
from util.db_connection import DBConnection

LINE = "=" * 78
DASH = "-" * 78


# =====================================================================================
# Application wiring: the app only knows the INTERFACES
# =====================================================================================
@dataclass
class App:
    venues: IVenueService
    events: IEventService
    attendees: IAttendeeService
    tickets: ITicketService
    vendors: IVendorService
    bookings: IVendorBookingService
    reports: ReportGenerator
    db_name: str


def build_app() -> App:
    db = DatabaseContext()
    row = db.fetch_one("SELECT DB_NAME()")                    # proves the connection works
    venues = VenueService(db)
    events = EventService(db)
    attendees = AttendeeService(db)
    tickets = TicketService(events, attendees, db)
    vendors = VendorService(db)
    bookings = VendorBookingService(events, vendors, db)
    return App(venues, events, attendees, tickets, vendors, bookings, ReportGenerator(), row[0])


# =====================================================================================
# Printing helpers
# =====================================================================================
def banner(title: str) -> None:
    print()
    print(LINE)
    print(title)
    print(LINE)


def section(title: str) -> None:
    print()
    print(DASH)
    print(title)
    print(DASH)


def ok(text: str) -> None:
    print(f"   [OK]       {text}")


def print_table(headers: list, rows: list) -> None:
    if not rows:
        print("   (no records)")
        return
    text = [[str(cell) for cell in row] for row in rows]
    widths = [max(len(h), *(len(r[i]) for r in text)) for i, h in enumerate(headers)]
    print("   " + " | ".join(h.ljust(w) for h, w in zip(headers, widths)))
    print("   " + "-+-".join("-" * w for w in widths))
    for r in text:
        print("   " + " | ".join(cell.ljust(w) for cell, w in zip(r, widths)))
    print(f"   ({len(rows)} record{'s' if len(rows) != 1 else ''})")


def money(value) -> str:
    return f"{Decimal(value):,.2f}"


def show_venues(items) -> None:
    print_table(["ID", "Venue", "City", "Capacity"],
                [[v.venue_id, v.venue_name, v.city, v.capacity] for v in items])


def show_events(items) -> None:
    print_table(["ID", "Event", "Venue", "Date", "Sold/Capacity", "Status"],
                [[e.event_id, e.event_name, e.venue.venue_name, f"{e.event_date:%Y-%m-%d %H:%M}",
                  f"{e.tickets_sold}/{e.venue.capacity}", e.status] for e in items])


def show_attendees(items) -> None:
    print_table(["ID", "First name", "Last name", "Email"],
                [[a.attendee_id, a.first_name, a.last_name, a.email] for a in items])


def show_tickets(items) -> None:
    print_table(["ID", "Event", "Attendee", "Type", "Price (INR)", "Purchased", "Refunded"],
                [[t.ticket_id, t.event.event_name, f"{t.attendee.first_name} {t.attendee.last_name}",
                  t.ticket_type, money(t.price), f"{t.purchase_date:%Y-%m-%d}",
                  "Yes" if t.is_refunded else "No"] for t in items])


def show_vendors(items) -> None:
    print_table(["ID", "Vendor", "Service"], [[v.vendor_id, v.vendor_name, v.service_type] for v in items])


def show_bookings(items) -> None:
    print_table(["ID", "Event", "Vendor", "Date", "Cost (INR)"],
                [[b.booking_id, b.event.event_name, b.vendor.vendor_name,
                  f"{b.booking_date:%Y-%m-%d}", money(b.cost)] for b in items])


# =====================================================================================
# Input helpers: they keep asking until the value is valid
# =====================================================================================
def _read(prompt: str, default=None) -> str:
    suffix = f" [{default}]" if default is not None else ""
    return input(f"   {prompt}{suffix}: ").strip()


def ask_text(prompt: str, default=None, required: bool = True) -> str:
    while True:
        value = _read(prompt, default)
        if value:
            return value
        if default is not None:
            return str(default)
        if not required:
            return ""
        print("   [INVALID] This value is required.")


def ask_int(prompt: str, minimum: int | None = None, default: int | None = None) -> int:
    while True:
        value = _read(prompt, default)
        if not value and default is not None:
            return default
        try:
            number = int(value)
        except ValueError:
            print("   [INVALID] Please enter a whole number (for example 5).")
            continue
        if minimum is not None and number < minimum:
            print(f"   [INVALID] The value must be at least {minimum}.")
            continue
        return number


def ask_decimal(prompt: str, default=None) -> Decimal:
    while True:
        value = _read(prompt, default)
        if not value and default is not None:
            return Decimal(str(default))
        try:
            number = Decimal(value)
            if not number.is_finite():
                raise InvalidOperation
            return number
        except InvalidOperation:
            print("   [INVALID] Please enter a number (for example 1500 or 1500.50).")


def ask_datetime(prompt: str, default: datetime | None = None) -> datetime:
    shown = f"{default:%Y-%m-%d %H:%M}" if default is not None else None
    while True:
        value = _read(prompt, shown)
        if not value and default is not None:
            return default
        for pattern in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return datetime.strptime(value, pattern)
            except ValueError:
                pass
        print("   [INVALID] Use the format YYYY-MM-DD HH:MM (for example 2035-06-01 18:00).")


def ask_date(prompt: str, default=None):
    shown = f"{default:%Y-%m-%d}" if default is not None else None
    while True:
        value = _read(prompt, shown)
        if not value and default is not None:
            return default
        try:
            return datetime.strptime(value, "%Y-%m-%d").date()
        except ValueError:
            print("   [INVALID] Use the format YYYY-MM-DD (for example 2026-12-05).")


def ask_option(prompt: str, options: list, default=None) -> str:
    labels = ", ".join(f"{i}={o}" for i, o in enumerate(options, start=1))
    shown_default = options.index(default) + 1 if default is not None else None
    while True:
        value = _read(f"{prompt} ({labels})", shown_default)
        if not value and default is not None:
            return default
        if value.isdigit() and 1 <= int(value) <= len(options):
            return options[int(value) - 1]
        print("   [INVALID] Choose one of the listed numbers.")


def ask_yes_no(prompt: str, default: bool = False) -> bool:
    while True:
        value = _read(f"{prompt} (y/n)", "y" if default else "n").lower()
        if not value:
            return default
        if value in ("y", "yes"):
            return True
        if value in ("n", "no"):
            return False
        print("   [INVALID] Please answer y or n.")


# =====================================================================================
# Error handling: every action runs through guarded(), so the console never crashes
# =====================================================================================
def guarded(action) -> None:
    try:
        action()
    except EventNotFoundError as e:
        print(f"   [NOT FOUND] {e}")
    except DuplicateAttendeeError as e:
        print(f"   [REJECTED] Duplicate attendee: {e}")
    except VenueCapacityExceededError as e:
        print(f"   [REJECTED] {e}")
    except VendorDoubleBookingError as e:
        print(f"   [REJECTED] {e}")
    except EventCancellationError as e:
        print(f"   [REJECTED] {e}")
    except InvalidTicketPriceError as e:
        print(f"   [REJECTED] {e}")
    except RefundProcessingError as e:
        print(f"   [REFUND FAILED] {e}")
    except DatabaseOperationError as e:
        print(f"   [DATABASE ERROR] {e}")
    except ValueError as e:
        print(f"   [INVALID] {e}")
    except KeyboardInterrupt:
        print("\n   [CANCELLED] Operation cancelled.")
    except Exception as e:                                    # last safety net: never crash
        print(f"   [UNEXPECTED ERROR] {type(e).__name__}: {e}")


def run_menu(title: str, items: list) -> None:
    """items = [(label, function), ...]. Loops until the user chooses 0."""
    while True:
        section(title)
        for number, (label, _) in enumerate(items, start=1):
            print(f"   {number}. {label}")
        print("   0. Back to main menu")
        choice = input("   Enter your choice: ").strip()
        if choice == "0":
            return
        if choice.isdigit() and 1 <= int(choice) <= len(items):
            print()
            guarded(items[int(choice) - 1][1])
        else:
            print("   [INVALID] Please choose a number from the menu.")


# =====================================================================================
# 1-6: CRUD menus
# =====================================================================================
def venue_menu(app: App) -> None:
    def get_one():
        venue_id = ask_int("Venue ID", 1)
        venue = app.venues.get_venue_by_id(venue_id)
        show_venues([venue]) if venue else print(f"   [NOT FOUND] Venue #{venue_id} does not exist.")

    def add():
        venue = Venue(0, ask_text("Venue name"), ask_text("City"), ask_int("Capacity", 1))
        saved = app.venues.add_venue(venue)
        ok(f"Venue added with ID {saved.venue_id}")
        show_venues([saved])

    def update():
        venue_id = ask_int("Venue ID to update", 1)
        venue = app.venues.get_venue_by_id(venue_id)
        if venue is None:
            print(f"   [NOT FOUND] Venue #{venue_id} does not exist.")
            return
        venue.venue_name = ask_text("Venue name", venue.venue_name)
        venue.city = ask_text("City", venue.city)
        venue.capacity = ask_int("Capacity", 1, venue.capacity)
        ok("Venue updated") if app.venues.update_venue(venue) else print("   [NOT FOUND] Nothing updated.")

    def delete():
        venue_id = ask_int("Venue ID to delete", 1)
        if ask_yes_no(f"Really delete venue #{venue_id}?"):
            ok(f"Venue #{venue_id} deleted") if app.venues.delete_venue(venue_id) \
                else print(f"   [NOT FOUND] Venue #{venue_id} does not exist.")

    run_menu("VENUE OPERATIONS", [
        ("Get venue by ID", get_one), ("Get all venues", lambda: show_venues(app.venues.get_all_venues())),
        ("Add venue", add), ("Update venue", update), ("Delete venue", delete)])


def event_menu(app: App) -> None:
    def get_one():
        show_events([app.events.get_event_by_id(ask_int("Event ID", 1))])

    def add():
        name = ask_text("Event name")
        venue_id = ask_int("Venue ID", 1)
        venue = app.venues.get_venue_by_id(venue_id)
        if venue is None:
            print(f"   [NOT FOUND] Venue #{venue_id} does not exist.")
            return
        event = Event(0, name, venue, ask_datetime("Event date and time (YYYY-MM-DD HH:MM)"))
        saved = app.events.add_event(event)
        ok(f"Event added with ID {saved.event_id}")
        show_events([saved])

    def update():
        event = app.events.get_event_by_id(ask_int("Event ID to update", 1))
        event.event_name = ask_text("Event name", event.event_name)
        event.event_date = ask_datetime("Event date and time (YYYY-MM-DD HH:MM)", event.event_date)
        event.status = ask_option("Status", list(Event.VALID_STATUSES), event.status)
        venue_id = ask_int("Venue ID", 1, event.venue.venue_id)
        if venue_id != event.venue.venue_id:
            venue = app.venues.get_venue_by_id(venue_id)
            if venue is None:
                print(f"   [NOT FOUND] Venue #{venue_id} does not exist.")
                return
            event.venue = venue
        ok("Event updated") if app.events.update_event(event) else print("   [NOT FOUND] Nothing updated.")

    def delete():
        event_id = ask_int("Event ID to delete", 1)
        if ask_yes_no(f"Really delete event #{event_id}?"):
            app.events.delete_event(event_id)
            ok(f"Event #{event_id} deleted")

    run_menu("EVENT OPERATIONS", [
        ("Get event by ID", get_one), ("Get all events", lambda: show_events(app.events.get_all_events())),
        ("Add event", add), ("Update event", update), ("Delete event", delete)])


def attendee_menu(app: App) -> None:
    def get_one():
        attendee_id = ask_int("Attendee ID", 1)
        attendee = app.attendees.get_attendee_by_id(attendee_id)
        show_attendees([attendee]) if attendee else print(f"   [NOT FOUND] Attendee #{attendee_id} does not exist.")

    def add():
        attendee = Attendee(0, ask_text("First name"), ask_text("Last name"))
        attendee.email = ask_text("Email")                    # validated by the setter
        saved = app.attendees.add_attendee(attendee)
        ok(f"Attendee added with ID {saved.attendee_id}")
        show_attendees([saved])

    def update():
        attendee_id = ask_int("Attendee ID to update", 1)
        attendee = app.attendees.get_attendee_by_id(attendee_id)
        if attendee is None:
            print(f"   [NOT FOUND] Attendee #{attendee_id} does not exist.")
            return
        attendee.first_name = ask_text("First name", attendee.first_name)
        attendee.last_name = ask_text("Last name", attendee.last_name)
        attendee.email = ask_text("Email", attendee.email)
        ok("Attendee updated") if app.attendees.update_attendee(attendee) else print("   [NOT FOUND] Nothing updated.")

    def delete():
        attendee_id = ask_int("Attendee ID to delete", 1)
        if ask_yes_no(f"Really delete attendee #{attendee_id}?"):
            ok(f"Attendee #{attendee_id} deleted") if app.attendees.delete_attendee(attendee_id) \
                else print(f"   [NOT FOUND] Attendee #{attendee_id} does not exist.")

    run_menu("ATTENDEE OPERATIONS", [
        ("Get attendee by ID", get_one),
        ("Get all attendees", lambda: show_attendees(app.attendees.get_all_attendees())),
        ("Add attendee", add), ("Update attendee", update), ("Delete attendee", delete)])


def new_ticket(app: App):
    """Ask for ticket details and build a GeneralAdmissionTicket or VipTicket object."""
    event_id = ask_int("Event ID", 1)
    event = app.events.get_event_by_id(event_id)
    attendee_id = ask_int("Attendee ID", 1)
    attendee = app.attendees.get_attendee_by_id(attendee_id)
    if attendee is None:
        print(f"   [NOT FOUND] Attendee #{attendee_id} does not exist.")
        return None
    kind = ask_option("Ticket type", ["GeneralAdmission", "VIP"])
    ticket_class = VipTicket if kind == "VIP" else GeneralAdmissionTicket
    return ticket_class(0, event, attendee, ask_decimal("Price (INR)"))   # negative price -> InvalidTicketPriceError


def ticket_menu(app: App) -> None:
    def get_one():
        ticket_id = ask_int("Ticket ID", 1)
        ticket = app.tickets.get_ticket_by_id(ticket_id)
        show_tickets([ticket]) if ticket else print(f"   [NOT FOUND] Ticket #{ticket_id} does not exist.")

    def get_all():
        tickets = app.tickets.get_all_tickets()
        limit = ask_int(f"How many of the {len(tickets)} tickets to display", 1, 20)
        show_tickets(tickets[:limit])

    def add():
        ticket = new_ticket(app)
        if ticket is not None:
            saved = app.tickets.add_ticket(ticket)
            ok(f"Ticket record added with ID {saved.ticket_id} (the event's sold count is NOT changed; "
               f"use Domain operations > Sell ticket for a real sale)")
            show_tickets([saved])

    def update():
        ticket_id = ask_int("Ticket ID to update", 1)
        ticket = app.tickets.get_ticket_by_id(ticket_id)
        if ticket is None:
            print(f"   [NOT FOUND] Ticket #{ticket_id} does not exist.")
            return
        ticket.price = ask_decimal("Price (INR)", ticket.price)
        ok("Ticket updated") if app.tickets.update_ticket(ticket) else print("   [NOT FOUND] Nothing updated.")

    def delete():
        ticket_id = ask_int("Ticket ID to delete", 1)
        if ask_yes_no(f"Really delete ticket #{ticket_id}?"):
            ok(f"Ticket #{ticket_id} deleted") if app.tickets.delete_ticket(ticket_id) \
                else print(f"   [NOT FOUND] Ticket #{ticket_id} does not exist.")

    run_menu("TICKET OPERATIONS", [
        ("Get ticket by ID", get_one), ("Get all tickets", get_all),
        ("Add ticket record", add), ("Update ticket price", update), ("Delete ticket", delete)])


def vendor_menu(app: App) -> None:
    def get_one():
        vendor_id = ask_int("Vendor ID", 1)
        vendor = app.vendors.get_vendor_by_id(vendor_id)
        show_vendors([vendor]) if vendor else print(f"   [NOT FOUND] Vendor #{vendor_id} does not exist.")

    def add():
        saved = app.vendors.add_vendor(Vendor(0, ask_text("Vendor name"), ask_text("Service type")))
        ok(f"Vendor added with ID {saved.vendor_id}")
        show_vendors([saved])

    def update():
        vendor_id = ask_int("Vendor ID to update", 1)
        vendor = app.vendors.get_vendor_by_id(vendor_id)
        if vendor is None:
            print(f"   [NOT FOUND] Vendor #{vendor_id} does not exist.")
            return
        vendor.vendor_name = ask_text("Vendor name", vendor.vendor_name)
        vendor.service_type = ask_text("Service type", vendor.service_type)
        ok("Vendor updated") if app.vendors.update_vendor(vendor) else print("   [NOT FOUND] Nothing updated.")

    def delete():
        vendor_id = ask_int("Vendor ID to delete", 1)
        if ask_yes_no(f"Really delete vendor #{vendor_id}?"):
            ok(f"Vendor #{vendor_id} deleted") if app.vendors.delete_vendor(vendor_id) \
                else print(f"   [NOT FOUND] Vendor #{vendor_id} does not exist.")

    run_menu("VENDOR OPERATIONS", [
        ("Get vendor by ID", get_one), ("Get all vendors", lambda: show_vendors(app.vendors.get_all_vendors())),
        ("Add vendor", add), ("Update vendor", update), ("Delete vendor", delete)])


def booking_menu(app: App) -> None:
    def build_booking():
        event = app.events.get_event_by_id(ask_int("Event ID", 1))
        vendor_id = ask_int("Vendor ID", 1)
        vendor = app.vendors.get_vendor_by_id(vendor_id)
        if vendor is None:
            print(f"   [NOT FOUND] Vendor #{vendor_id} does not exist.")
            return None
        booking = VendorBooking(0, event, vendor, ask_decimal("Cost (INR)"))
        booking.booking_date = ask_date("Booking date (YYYY-MM-DD)", event.event_date.date())
        return booking

    def get_one():
        booking_id = ask_int("Booking ID", 1)
        booking = app.bookings.get_vendor_booking_by_id(booking_id)
        show_bookings([booking]) if booking else print(f"   [NOT FOUND] Booking #{booking_id} does not exist.")

    def add():
        booking = build_booking()
        if booking is not None:
            saved = app.bookings.add_vendor_booking(booking)
            ok(f"Booking added with ID {saved.booking_id}")
            show_bookings([saved])

    def update():
        booking_id = ask_int("Booking ID to update", 1)
        booking = app.bookings.get_vendor_booking_by_id(booking_id)
        if booking is None:
            print(f"   [NOT FOUND] Booking #{booking_id} does not exist.")
            return
        booking.cost = ask_decimal("Cost (INR)", booking.cost)
        booking.booking_date = ask_date("Booking date (YYYY-MM-DD)", booking.booking_date)
        ok("Booking updated") if app.bookings.update_vendor_booking(booking) else print("   [NOT FOUND] Nothing updated.")

    def delete():
        booking_id = ask_int("Booking ID to delete", 1)
        if ask_yes_no(f"Really delete booking #{booking_id}?"):
            ok(f"Booking #{booking_id} deleted") if app.bookings.delete_vendor_booking(booking_id) \
                else print(f"   [NOT FOUND] Booking #{booking_id} does not exist.")

    run_menu("VENDOR BOOKING OPERATIONS", [
        ("Get booking by ID", get_one),
        ("Get all bookings", lambda: show_bookings(app.bookings.get_all_vendor_bookings())),
        ("Add booking", add), ("Update booking", update), ("Delete booking", delete)])


# =====================================================================================
# 7: Domain operations
# =====================================================================================
def domain_menu(app: App) -> None:
    def sell_ticket():
        ticket = new_ticket(app)
        if ticket is None:
            return
        event_id = ticket.event.event_id
        saved = app.tickets.purchase_ticket(ticket)
        ok(f"Ticket #{saved.ticket_id} sold.")
        print(f"   {saved.issue()}")
        print(f"   Seats left for '{saved.event.event_name}': {app.events.get_remaining_capacity(event_id)}")

    def cancel_event():
        event = app.events.cancel_event(ask_int("Event ID to cancel", 1))
        ok(f"'{event.event_name}' cancelled -> status {event.status}")

    def bulk_refund():
        event_id = ask_int("Cancelled event ID to refund", 1)
        simulate = ask_yes_no("Simulate payment-gateway failures for the demo?", False)
        service = DbRefundService(app.events, app.tickets,
                                  gateway=FlakyRefundGateway() if simulate else None)
        print()
        print_refund_summary(service.process_bulk_refund(event_id))

    def book_vendor():
        event = app.events.get_event_by_id(ask_int("Event ID", 1))
        vendor_id = ask_int("Vendor ID", 1)
        vendor = app.vendors.get_vendor_by_id(vendor_id)
        if vendor is None:
            print(f"   [NOT FOUND] Vendor #{vendor_id} does not exist.")
            return
        saved = app.bookings.book_vendor(VendorBooking(0, event, vendor, ask_decimal("Cost (INR)")))
        ok(str(saved))

    def vendor_available():
        vendor_id = ask_int("Vendor ID", 1)
        day = ask_date("Date (YYYY-MM-DD)")
        free = app.vendors.is_vendor_available(vendor_id, day)
        print(f"   Vendor #{vendor_id} on {day:%d %b %Y}: {'AVAILABLE' if free else 'ALREADY BOOKED'}")

    def register_attendee():
        attendee = Attendee(0, ask_text("First name"), ask_text("Last name"))
        attendee.email = ask_text("Email")
        saved = app.attendees.register_attendee(attendee)
        ok(f"Registered -> {saved}")

    def remaining():
        event_id = ask_int("Event ID", 1)
        print(f"   Remaining capacity of event #{event_id}: {app.events.get_remaining_capacity(event_id)}")

    def refund_one():
        ticket_id = ask_int("Ticket ID to refund", 1)
        ok(f"Ticket #{ticket_id} refunded -> INR {money(app.tickets.refund_ticket(ticket_id))}")

    run_menu("DOMAIN OPERATIONS", [
        ("Sell ticket (checks capacity)", sell_ticket), ("Cancel event", cancel_event),
        ("Bulk refund for a cancelled event", bulk_refund), ("Book vendor (calendar check)", book_vendor),
        ("Check vendor availability", vendor_available), ("Register attendee", register_attendee),
        ("Remaining capacity of an event", remaining), ("Refund a single ticket", refund_one)])


# =====================================================================================
# 8: Reports
# =====================================================================================
def reports_menu(app: App) -> None:
    def top_grossing(n=None):
        n = n if n is not None else ask_int("How many top events", 1, 3)
        section(f"Report 1: Top {n} grossing events")
        rows = app.reports.get_top_grossing_events(app.tickets.get_all_tickets(), n)
        for rank, (event, total) in enumerate(rows, start=1):
            print(f"   {rank}. {event.event_name} -> INR {total:,.2f}")
        if not rows:
            print("   (no data)")

    def near_capacity(threshold=None):
        threshold = threshold if threshold is not None else ask_int("Threshold percent", 0, 80)
        section(f"Report 2: Events more than {threshold}% full")
        rows = app.reports.get_venues_near_capacity(app.events.get_all_events(), threshold)
        for event, percent in rows:
            print(f"   {event.event_name} at {event.venue.venue_name}: "
                  f"{event.tickets_sold}/{event.venue.capacity} sold ({percent:.1f}%)")
        if not rows:
            print("   (no event is above that threshold)")

    def utilization():
        section("Report 3: Vendor utilization (bookings per vendor)")
        rows = app.reports.get_vendor_utilization(app.bookings.get_all_vendor_bookings())
        for vendor, count in rows:
            print(f"   {vendor.vendor_name} -> {count} booking(s)")
        if not rows:
            print("   (no bookings)")

    def monthly():
        section("Report 4: Monthly ticket sales (by purchase month)")
        rows = app.reports.get_monthly_ticket_sales(app.tickets.get_all_tickets())
        for month, count in rows:
            print(f"   {month} -> {count} ticket(s)")
        print(f"   Total -> {sum(count for _, count in rows)} ticket(s)")

    def profitability():
        section("Report 5: Event profitability (ticket revenue - vendor cost)")
        rows = app.reports.get_event_profitability(
            app.events.get_all_events(), app.tickets.get_all_tickets(),
            app.bookings.get_all_vendor_bookings())
        for rank, row in enumerate(rows, start=1):
            print(f"   {rank}. {row.event.event_name} [{row.event.status}] | revenue {row.ticket_revenue:,.2f} | "
                  f"vendor cost {row.vendor_cost:,.2f} | profit {row.profit:,.2f}")
        losers = ", ".join(r.event.event_name for r in rows if r.profit < 0)
        print(f"   Loss-making events: {losers if losers else 'none'}")

    def repeat(minimum=None):
        minimum = minimum if minimum is not None else ask_int("Minimum distinct events (more than)", 0, 3)
        section(f"Report 6: Attendees who attended MORE than {minimum} distinct events")
        rows = app.reports.get_repeat_attendees(app.tickets.get_all_tickets(), minimum)
        print(f"   {len(rows)} attendee(s) qualify" + ("; first 5:" if rows else ""))
        for person, count in rows[:5]:
            print(f"   {person.first_name} {person.last_name} -> {count} distinct events")

    def everything():
        top_grossing(3)
        near_capacity(80)
        utilization()
        monthly()
        profitability()
        repeat(3)

    run_menu("REPORTS", [
        ("Top grossing events", top_grossing), ("Venues near capacity", near_capacity),
        ("Vendor utilization", utilization), ("Monthly ticket sales", monthly),
        ("Event profitability", profitability), ("Repeat attendees", repeat),
        ("Run ALL six reports", everything)])


# =====================================================================================
# 9: Concurrency demo
# =====================================================================================
def concurrency_menu(app: App) -> None:
    print("   NOTE: the four scenarios run on an in-memory copy of the sample data, so your")
    print("   database is not changed. Each scenario prints before/after timestamps.")
    concurrency_demo.main()


# =====================================================================================
# Main loop
# =====================================================================================
MAIN_MENU = [
    ("1", "Venue operations", venue_menu), ("2", "Event operations", event_menu),
    ("3", "Attendee operations", attendee_menu), ("4", "Ticket operations", ticket_menu),
    ("5", "Vendor operations", vendor_menu), ("6", "Vendor booking operations", booking_menu),
    ("7", "Domain operations (sell ticket, cancel event, refunds, vendor booking)", domain_menu),
    ("8", "Reports", reports_menu), ("9", "Concurrency demo", concurrency_menu),
]


def main() -> int:
    banner("EVENTPRO - Event Management Platform (Skyline Events Collective)")
    try:
        app = build_app()
    except (DatabaseOperationError, FileNotFoundError, ValueError) as e:
        print(f"   [STARTUP ERROR] {e}")
        print("   Check db.properties (hostname, database, driver) and that SQL Server is running.")
        return 1
    print(f"   Connected to database '{app.db_name}' on SQL Server.")

    handlers = {key: handler for key, _, handler in MAIN_MENU}
    try:
        while True:
            section("MAIN MENU")
            for key, label, _ in MAIN_MENU:
                print(f"   {key}. {label}")
            print("   0. Exit")
            choice = input("   Enter your choice: ").strip()
            if choice == "0":
                break
            if choice in handlers:
                guarded(lambda: handlers[choice](app))
            else:
                print("   [INVALID] Please choose a number from the menu (0-9).")
    except (EOFError, KeyboardInterrupt):
        print()
    finally:
        DBConnection.close_connection()
    print("\n   Connection closed. Thank you for using EventPro. Goodbye!")
    return 0


if __name__ == "__main__":
    sys.exit(main())