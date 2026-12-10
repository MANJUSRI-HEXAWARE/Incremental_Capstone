"""Sprint 3 demo: services, the 7 custom exceptions and the 6 reports (all in memory).

Run from the project root:   python -m main.sprint3_demo
"""
from datetime import date, datetime

from entity.attendee import Attendee
from entity.event import Event
from entity.general_admission_ticket import GeneralAdmissionTicket
from entity.vendor import Vendor
from entity.vendor_booking import VendorBooking
from entity.venue import Venue
from exception.duplicate_attendee_error import DuplicateAttendeeError
from exception.event_cancellation_error import EventCancellationError
from exception.event_not_found_error import EventNotFoundError
from exception.invalid_ticket_price_error import InvalidTicketPriceError
from exception.vendor_double_booking_error import VendorDoubleBookingError
from exception.venue_capacity_exceeded_error import VenueCapacityExceededError
from main.demo_support import (FlakyRefundGateway, banner, build_context, ok, print_refund_summary,
                               rejected, show, step)


# =====================================================================================
def section_services() -> None:
    banner("1. SERVICES RUNNING ON IN-MEMORY DATA (all 30 CRUD methods)")
    ctx = build_context()
    step("Sample data loaded (same data as the Sprint 1 SQL scripts)")
    print(f"   Venues {len(ctx.venue_service.get_all_venues())}, "
          f"Events {len(ctx.event_service.get_all_events())}, "
          f"Attendees {len(ctx.attendee_service.get_all_attendees())}, "
          f"Tickets {len(ctx.ticket_service.get_all_tickets())}, "
          f"Vendors {len(ctx.vendor_service.get_all_vendors())}, "
          f"Vendor bookings {len(ctx.vendor_booking_service.get_all_vendor_bookings())}")

    step("VenueService")
    venue = ctx.venue_service.add_venue(Venue(0, "Demo Dome", "Pune", 500))
    show("add_venue", venue)
    show("get_venue_by_id(11)", ctx.venue_service.get_venue_by_id(11))
    venue.capacity = 600
    show("update_venue (capacity 500 -> 600)", ctx.venue_service.update_venue(venue))
    show("get_all_venues", f"{len(ctx.venue_service.get_all_venues())} venues")
    show("delete_venue(11)", ctx.venue_service.delete_venue(11))
    show("get_venue_by_id(11)", ctx.venue_service.get_venue_by_id(11))

    step("EventService")
    event = ctx.event_service.add_event(
        Event(0, "Demo Expo", ctx.venue_service.get_venue_by_id(1), datetime(2030, 1, 1, 10, 0)))
    show("add_event", event)
    show("get_event_by_id(13)", ctx.event_service.get_event_by_id(13))
    event.event_name = "Demo Expo (renamed)"
    show("update_event (renamed)", ctx.event_service.update_event(event))
    show("get_all_events", f"{len(ctx.event_service.get_all_events())} events")
    show("get_remaining_capacity(13)", ctx.event_service.get_remaining_capacity(13))
    show("delete_event(13)", ctx.event_service.delete_event(13))
    try:
        ctx.event_service.get_event_by_id(13)
    except EventNotFoundError as e:
        show("get_event_by_id(13)", f"EventNotFoundError: {e}")

    step("AttendeeService")
    attendee = ctx.attendee_service.add_attendee(Attendee(0, "Demo", "User", "demo.user@example.com"))
    show("add_attendee", attendee)
    show("get_attendee_by_id(16)", ctx.attendee_service.get_attendee_by_id(16))
    attendee.last_name = "Updated"
    show("update_attendee (last name -> Updated)", ctx.attendee_service.update_attendee(attendee))
    show("get_all_attendees", f"{len(ctx.attendee_service.get_all_attendees())} attendees")
    show("delete_attendee(16)", ctx.attendee_service.delete_attendee(16))
    show("get_attendee_by_id(16)", ctx.attendee_service.get_attendee_by_id(16))

    step("TicketService")
    rock = ctx.event_service.get_event_by_id(1)
    aarav = ctx.attendee_service.get_attendee_by_id(1)
    ticket = ctx.ticket_service.add_ticket(GeneralAdmissionTicket(0, rock, aarav, 999))
    show("add_ticket", ticket)
    show("get_ticket_by_id(241)", ctx.ticket_service.get_ticket_by_id(241))
    ticket.price = 1099
    show("update_ticket (price -> 1099)", ctx.ticket_service.update_ticket(ticket))
    show("get_all_tickets", f"{len(ctx.ticket_service.get_all_tickets())} tickets")
    show("delete_ticket(241)", ctx.ticket_service.delete_ticket(241))
    show("get_ticket_by_id(241)", ctx.ticket_service.get_ticket_by_id(241))

    step("VendorService")
    vendor = ctx.vendor_service.add_vendor(Vendor(0, "Demo Vendor", "Demo"))
    show("add_vendor", vendor)
    show("get_vendor_by_id(11)", ctx.vendor_service.get_vendor_by_id(11))
    vendor.service_type = "Testing"
    show("update_vendor (service type -> Testing)", ctx.vendor_service.update_vendor(vendor))
    show("get_all_vendors", f"{len(ctx.vendor_service.get_all_vendors())} vendors")
    show("delete_vendor(11)", ctx.vendor_service.delete_vendor(11))
    show("get_vendor_by_id(11)", ctx.vendor_service.get_vendor_by_id(11))
    show("is_vendor_available(1, 15 Mar 2026)", ctx.vendor_service.is_vendor_available(1, date(2026, 3, 15)))
    show("is_vendor_available(1, 16 Mar 2026)", ctx.vendor_service.is_vendor_available(1, date(2026, 3, 16)))

    step("VendorBookingService")
    winter = ctx.event_service.get_event_by_id(7)
    lighting = ctx.vendor_service.get_vendor_by_id(2)
    booking = ctx.vendor_booking_service.add_vendor_booking(VendorBooking(0, winter, lighting, 1234))
    show("add_vendor_booking", booking)
    show("get_vendor_booking_by_id(13)", ctx.vendor_booking_service.get_vendor_booking_by_id(13))
    booking.cost = 2000
    show("update_vendor_booking (cost -> 2000)", ctx.vendor_booking_service.update_vendor_booking(booking))
    show("get_all_vendor_bookings", f"{len(ctx.vendor_booking_service.get_all_vendor_bookings())} bookings")
    show("delete_vendor_booking(13)", ctx.vendor_booking_service.delete_vendor_booking(13))
    show("get_vendor_booking_by_id(13)", ctx.vendor_booking_service.get_vendor_booking_by_id(13))


# =====================================================================================
def section_exceptions() -> None:
    banner("2. THE 7 CUSTOM EXCEPTIONS (thrown by the right layer, handled by the caller)")
    ctx = build_context()
    attendee1 = ctx.attendee_service.get_attendee_by_id(1)

    step("1/7 VenueCapacityExceededError (thrown by Event.sell_ticket, sale rejected before payment)")
    art = ctx.event_service.get_event_by_id(10)
    print(f"   {art}")
    for n in range(1, 4):
        buyer = ctx.attendee_service.get_attendee_by_id(n)
        new_ticket = GeneralAdmissionTicket(0, art, buyer, 500)
        try:
            ctx.ticket_service.purchase_ticket(new_ticket)
            ok(f"ticket #{new_ticket.ticket_id} sold -> {art.tickets_sold}/{art.venue.capacity}")
        except VenueCapacityExceededError as e:
            rejected(str(e))

    step("2/7 VendorDoubleBookingError (thrown by VendorBookingService.book_vendor, booking rejected)")
    holiday = ctx.event_service.add_event(
        Event(0, "Holiday Concert", ctx.venue_service.get_venue_by_id(7), datetime(2026, 12, 5, 20, 0)))
    security = ctx.vendor_service.get_vendor_by_id(4)
    try:
        ctx.vendor_booking_service.book_vendor(VendorBooking(0, holiday, security, 4000))
    except VendorDoubleBookingError as e:
        rejected(str(e))
        print(f"   Conflicting event reported: {e.conflicting_event}")

    step("3/7 EventCancellationError (thrown by Event.cancel through EventService.cancel_event)")
    future = ctx.event_service.add_event(
        Event(0, "Future Gala", ctx.venue_service.get_venue_by_id(1), datetime(2030, 6, 1, 18, 0)))
    cancelled = ctx.event_service.cancel_event(future.event_id)
    ok(f"'{cancelled.event_name}' cancelled -> status {cancelled.status}")
    for event_id in (11, 1):
        try:
            ctx.event_service.cancel_event(event_id)
        except EventCancellationError as e:
            rejected(str(e))

    step("4/7 InvalidTicketPriceError (thrown by the Ticket constructor, rejected before saving)")
    try:
        GeneralAdmissionTicket(0, art, attendee1, -100)
    except InvalidTicketPriceError as e:
        rejected(str(e))
    free = GeneralAdmissionTicket(0, art, attendee1, 0)
    ok(f"price 0 accepted -> {free.price_as_money}")

    step("5/7 RefundProcessingError (thrown per ticket by the gateway; caught, retried, batch continues)")
    refund_ctx = build_context(gateway=FlakyRefundGateway())
    print_refund_summary(refund_ctx.refund_service.process_bulk_refund(11))

    step("6/7 EventNotFoundError (thrown by EventService.get_event_by_id, shown as 'not found')")
    try:
        ctx.event_service.get_event_by_id(999)
    except EventNotFoundError as e:
        rejected(str(e))

    step("7/7 DuplicateAttendeeError (thrown by AttendeeService.register_attendee)")
    new_person = ctx.attendee_service.register_attendee(Attendee(0, "New", "Person", "new.person@example.com"))
    ok(f"registered -> {new_person}")
    try:
        ctx.attendee_service.register_attendee(Attendee(0, "Fake", "Aarav", "aarav.sharma@example.com"))
    except DuplicateAttendeeError as e:
        rejected(str(e))

    print("\n   All 7 custom exceptions were thrown and handled.")


# =====================================================================================
def section_reports() -> None:
    banner("3. REPORTGENERATOR (6 reports + edge cases)")
    ctx = build_context()
    rg = ctx.report_generator
    tickets = ctx.ticket_service.get_all_tickets()
    events = ctx.event_service.get_all_events()
    bookings = ctx.vendor_booking_service.get_all_vendor_bookings()

    step("Report 1: GetTopGrossingEvents (top 3 by ticket revenue)")
    for rank, (event, total) in enumerate(rg.get_top_grossing_events(tickets, 3), start=1):
        print(f"   {rank}. {event.event_name} -> INR {total:,.2f}")

    step("Report 2: GetVenuesNearCapacity (more than 80% full)")
    for event, percent in rg.get_venues_near_capacity(events, 80):
        print(f"   {event.event_name} at {event.venue.venue_name}: "
              f"{event.tickets_sold}/{event.venue.capacity} sold ({percent:.1f}%)")
    step("Boundary check: events with 79, 80 and 81 of 100 seats sold, threshold 80%")
    hall = Venue(1, "Boundary Hall", "Test", 100)
    edge_events = [Event(1, "Below", hall, datetime(2030, 1, 1), 79),
                   Event(2, "On", hall, datetime(2030, 1, 1), 80),
                   Event(3, "Above", hall, datetime(2030, 1, 1), 81)]
    names = [f"{e.event_name} ({e.tickets_sold}/{e.venue.capacity})"
             for e, _ in rg.get_venues_near_capacity(edge_events, 80)]
    print(f"   returned: {names}")

    step("Report 3: GetVendorUtilization (bookings per vendor, highest first)")
    for vendor, count in rg.get_vendor_utilization(bookings):
        print(f"   {vendor.vendor_name} -> {count} booking(s)")

    step("Report 4: GetMonthlyTicketSales (tickets per purchase month)")
    monthly = rg.get_monthly_ticket_sales(tickets)
    for month, count in monthly:
        print(f"   {month} -> {count} ticket(s)")
    print(f"   Total -> {sum(count for _, count in monthly)} ticket(s)")

    step("Report 5: GetEventProfitability (ticket revenue - vendor cost, best first)")
    rows = rg.get_event_profitability(events, tickets, bookings)
    for rank, row in enumerate(rows, start=1):
        print(f"   {rank}. {row.event.event_name} [{row.event.status}] | revenue {row.ticket_revenue:,.2f} | "
              f"vendor cost {row.vendor_cost:,.2f} | profit {row.profit:,.2f}")
    losers = ", ".join(r.event.event_name for r in rows if r.profit < 0)
    print(f"   Loss-making events: {losers}")

    step("Report 6: GetRepeatAttendees (MORE than N distinct events)")
    more_than_3 = rg.get_repeat_attendees(tickets, 3)
    print(f"   More than 3 distinct events: {len(more_than_3)} attendees qualify; first 5:")
    for person, count in more_than_3[:5]:
        print(f"   {person.first_name} {person.last_name} -> {count} distinct events")
    print(f"   More than 4 distinct events: {len(rg.get_repeat_attendees(tickets, 4))} attendees qualify")

    step("Edge cases (empty input, zero, invalid arguments)")
    show("get_top_grossing_events([], 3)", rg.get_top_grossing_events([], 3))
    show("get_top_grossing_events(tickets, 0)", rg.get_top_grossing_events(tickets, 0))
    show("get_venues_near_capacity([], 80)", rg.get_venues_near_capacity([], 80))
    show("get_vendor_utilization([])", rg.get_vendor_utilization([]))
    show("get_monthly_ticket_sales([])", rg.get_monthly_ticket_sales([]))
    show("get_event_profitability([], [], [])", rg.get_event_profitability([], [], []))
    show("get_repeat_attendees([], 1)", rg.get_repeat_attendees([], 1))
    try:
        rg.get_venues_near_capacity(events, 150)
    except ValueError as e:
        show("get_venues_near_capacity(events, 150)", f"ValueError: {e}")


def main() -> None:
    banner("SPRINT 3 DEMO - services, exceptions and reports (in memory, no database)")
    section_services()
    section_exceptions()
    section_reports()
    banner("SPRINT 3 DEMO COMPLETE")


if __name__ == "__main__":
    main()