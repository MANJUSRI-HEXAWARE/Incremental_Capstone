"""Sprint 2 console demo: shows the EventPro domain model working WITHOUT a database.

Run from the project root:   python -m main.domain_demo
"""
from dataclasses import FrozenInstanceError
from datetime import datetime

from entity.attendee import Attendee
from entity.event import Event
from entity.general_admission_ticket import GeneralAdmissionTicket
from entity.money import Money
from entity.ticket import Ticket
from entity.venue import Venue
from entity.vendor import Vendor
from entity.vendor_booking import VendorBooking
from entity.vip_ticket import VipTicket
from exception.event_cancellation_error import EventCancellationError
from exception.invalid_ticket_price_error import InvalidTicketPriceError
from exception.vendor_double_booking_error import VendorDoubleBookingError
from exception.venue_capacity_exceeded_error import VenueCapacityExceededError

LINE = "=" * 78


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


def main() -> None:
    banner("SPRINT 2 DEMO - EventPro domain model (no database needed)")

    # ------------------------------------------------------------------ 1
    banner("1. CREATING OBJECTS (constructors + composition)")
    arena = Venue(1, "Skyline Arena", "Chennai", 5000)
    hall = Venue(10, "Community Hall", "Coimbatore", 3)          # tiny venue: used for the capacity rule
    rock = Event(1, "Rock Nation Live", arena, datetime(2030, 3, 15, 19, 0))
    art = Event(10, "Local Art Showcase", hall, datetime(2030, 1, 15, 15, 0))
    aarav = Attendee(1, "Aarav", "Sharma", "aarav.sharma@example.com")
    diya = Attendee(2, "Diya", "Patel", "diya.patel@example.com")

    step("Venues")
    print(f"   {arena}")
    print(f"   {hall}")
    step("Events (every Event HAS-A Venue)")
    print(f"   {rock}")
    print(f"   {art}")
    step("Attendees")
    print(f"   {aarav}")
    print(f"   {diya}")
    step("Default constructor (every parameter is optional)")
    blank = Venue()
    ok(f"Venue() created with defaults -> id={blank.venue_id}, capacity={blank.capacity}")

    # ------------------------------------------------------------------ 2
    banner("2. ENCAPSULATION (private fields + validating setters)")
    step("Setters reject invalid values")
    try:
        arena.capacity = 0
    except ValueError as e:
        rejected(f"capacity = 0 -> {e}")
    try:
        aarav.email = "not-an-email"
    except ValueError as e:
        rejected(f"email = 'not-an-email' -> {e}")
    try:
        art.tickets_sold = 99
    except VenueCapacityExceededError as e:
        rejected(f"tickets_sold = 99 -> {e}")
    step("Setters accept valid values")
    temp = Venue(99, "Temp Hall", "Kochi", 10)
    temp.capacity = 25
    ok(f"capacity changed 10 -> 25: {temp}")

    # ------------------------------------------------------------------ 3
    banner("3. INHERITANCE + RUNTIME POLYMORPHISM (Ticket -> GeneralAdmission / VIP)")
    t1 = GeneralAdmissionTicket(101, rock, aarav, 1500)
    t2 = VipTicket(102, rock, diya, 5000)                                   # default perks
    t3 = VipTicket(103, rock, aarav, 7500, ("Backstage pass", "Free parking"))
    t4 = GeneralAdmissionTicket(104, rock, diya, 0)                         # zero price is allowed
    tickets: list[Ticket] = [t1, t2, t3, t4]

    step("One loop over a list of Ticket objects; each object runs ITS OWN issue()")
    for ticket in tickets:                       # no isinstance / type checks here
        print(f"   {ticket.issue()}")
    step("The abstract class itself cannot be created")
    try:
        Ticket()
    except TypeError:
        rejected("Ticket() -> TypeError (abstract class cannot be instantiated)")

    # ------------------------------------------------------------------ 4
    banner("4. COMPOSITION + BUYING TICKETS")
    step("Attendees buy tickets (Attendee.purchase_ticket -> Event.sell_ticket)")
    for ticket in tickets:
        ticket.attendee.purchase_ticket(ticket)
        ok(f"{ticket.attendee.first_name} bought ticket #{ticket.ticket_id}")
    step("Composition: ticket -> event -> venue")
    print(f"   Ticket #{t1.ticket_id} -> event '{t1.event.event_name}' -> "
          f"venue '{t1.event.venue.venue_name}' ({t1.event.venue.city})")
    print(f"   {rock}")
    print(f"   Remaining capacity of '{rock.event_name}': {rock.get_remaining_capacity()}")
    print(f"   {aarav.first_name} holds {len(aarav.tickets)} ticket(s): "
          + ", ".join(f"#{t.ticket_id}" for t in aarav.tickets))

    # ------------------------------------------------------------------ 5
    banner("5. BUSINESS RULE: TICKETS SOLD CAN NEVER EXCEED VENUE CAPACITY")
    step(f"'{art.event_name}' is held in a venue with only {hall.capacity} seats; 4 people try to buy")
    for n in range(1, 5):
        ticket = GeneralAdmissionTicket(200 + n, art, aarav, 500)
        try:
            aarav.purchase_ticket(ticket)
            ok(f"Ticket #{ticket.ticket_id} sold -> {art.tickets_sold}/{hall.capacity} sold, "
               f"{art.get_remaining_capacity()} remaining")
        except VenueCapacityExceededError as e:
            rejected(f"Ticket #{ticket.ticket_id} -> {e}")
    print(f"   Final: tickets sold = {art.tickets_sold}, capacity = {hall.capacity}")

    # ------------------------------------------------------------------ 6
    banner("6. BUSINESS RULE: TICKET PRICE MUST BE NON-NEGATIVE")
    step("Create tickets with a negative price and with a zero price")
    try:
        GeneralAdmissionTicket(300, rock, aarav, -250)
    except InvalidTicketPriceError as e:
        rejected(f"price -250 -> {e}")
    free = GeneralAdmissionTicket(301, rock, aarav, 0)
    ok(f"price 0 accepted -> {free.price_as_money}")
    step("Change an existing ticket's price through the setter")
    try:
        t1.price = -1
    except InvalidTicketPriceError as e:
        rejected(f"t1.price = -1 -> {e}")

    # ------------------------------------------------------------------ 7
    banner("7. BUSINESS RULE: CANCELLING EVENTS")
    fest = Event(20, "Winter Music Fest", arena, datetime(2030, 12, 5, 17, 0))
    old = Event(21, "Old Concert", arena, datetime(2025, 3, 15, 19, 0))     # date already passed
    step("Cancel a scheduled future event")
    fest.cancel()
    ok(f"'{fest.event_name}' cancelled -> status is now {fest.status}")
    step("Cancel the same event again")
    try:
        fest.cancel()
    except EventCancellationError as e:
        rejected(str(e))
    step("Cancel an event whose date has already passed")
    try:
        old.cancel()
    except EventCancellationError as e:
        rejected(str(e))

    # ------------------------------------------------------------------ 8
    banner("8. BUSINESS RULE: A VENDOR CANNOT BE BOOKED TWICE ON THE SAME DATE")
    caterer = Vendor(1, "Spice Route Catering", "Catering")
    gala = Event(30, "New Year Gala", arena, datetime(2030, 12, 31, 21, 0))
    expo = Event(31, "Startup Expo", arena, datetime(2030, 12, 31, 10, 0))   # same DATE, different time
    spring = Event(32, "Spring Food Festival", arena, datetime(2031, 5, 10, 11, 0))
    day = gala.event_date.date()

    step(f"Is '{caterer.vendor_name}' free on {day:%d %b %Y}?")
    print(f"   is_available -> {caterer.is_available(day)}")
    step(f"Confirm booking #1 for '{gala.event_name}'")
    booking1 = VendorBooking(1, gala, caterer, 12000)
    booking1.confirm()
    ok(str(booking1))
    step(f"Is the vendor still free on {day:%d %b %Y}?")
    print(f"   is_available -> {caterer.is_available(day)}")
    step(f"Try to book the same vendor for '{expo.event_name}' on the same date")
    booking2 = VendorBooking(2, expo, caterer, 9000)
    try:
        booking2.confirm()
    except VendorDoubleBookingError as e:
        rejected(str(e))
        print(f"   Conflicting event: {e.conflicting_event}")
    step(f"Book the same vendor on a different date ('{spring.event_name}', {spring.event_date:%d %b %Y})")
    booking3 = VendorBooking(3, spring, caterer, 15000)
    booking3.confirm()
    ok(str(booking3))
    step("Create a booking with a negative cost")
    try:
        VendorBooking(4, spring, caterer, -1)
    except ValueError as e:
        rejected(str(e))
    print(f"\n   Bookings held by '{caterer.vendor_name}': {len(caterer.bookings)}")

    # ------------------------------------------------------------------ 9
    banner("9. REFUNDS")
    step("Refund a ticket")
    refunded = t2.refund()
    ok(f"Ticket #{t2.ticket_id} refunded -> {Money(refunded)} (is_refunded = {t2.is_refunded})")
    step("Refund the same ticket again")
    try:
        t2.refund()
    except ValueError as e:
        rejected(str(e))

    # ------------------------------------------------------------------ 10
    banner("10. IMMUTABLE VALUE TYPES")
    step("Money is a frozen dataclass (immutable value object)")
    price = t1.price_as_money
    print(f"   Ticket #{t1.ticket_id} price as Money -> {price}")
    try:
        price.amount = 1
    except FrozenInstanceError:
        rejected("Money.amount = 1 -> FrozenInstanceError (immutable)")
    try:
        t2.perks.append("x")
    except AttributeError:
        rejected("perks.append('x') -> AttributeError (perks is an immutable tuple)")

    banner("DEMO COMPLETE - encapsulation, inheritance, polymorphism, composition and all rules shown")


if __name__ == "__main__":
    main()