from __future__ import annotations

import threading
from datetime import date, datetime
from decimal import Decimal

from dao.i_attendee_service import IAttendeeService
from dao.i_event_service import IEventService
from dao.i_ticket_service import ITicketService
from dao.i_vendor_booking_service import IVendorBookingService
from dao.i_vendor_service import IVendorService
from dao.i_venue_service import IVenueService
from entity.attendee import Attendee
from entity.event import Event
from entity.ticket import Ticket
from entity.vendor import Vendor
from entity.vendor_booking import VendorBooking
from entity.venue import Venue
from exception.duplicate_attendee_error import DuplicateAttendeeError
from exception.event_not_found_error import EventNotFoundError
from exception.invalid_ticket_price_error import InvalidTicketPriceError


class _Store:
    """A tiny thread-safe 'table': rows by id, with auto-generated ids (like IDENTITY)."""

    def __init__(self, id_attr: str):
        self._id_attr = id_attr
        self._rows: dict = {}
        self._next_id = 1
        self._lock = threading.RLock()

    def add(self, entity):
        with self._lock:
            entity_id = getattr(entity, self._id_attr)
            if not entity_id:                                  # id 0 = "please generate one"
                entity_id = self._next_id
                setattr(entity, self._id_attr, entity_id)
            elif entity_id in self._rows:
                raise ValueError(f"Duplicate id {entity_id}")
            self._rows[entity_id] = entity
            self._next_id = max(self._next_id, entity_id + 1)
            return entity

    def get(self, entity_id):
        with self._lock:
            return self._rows.get(entity_id)

    def all(self) -> list:
        with self._lock:
            return list(self._rows.values())

    def update(self, entity) -> bool:
        with self._lock:
            entity_id = getattr(entity, self._id_attr)
            if entity_id not in self._rows:
                return False
            self._rows[entity_id] = entity
            return True

    def delete(self, entity_id) -> bool:
        with self._lock:
            return self._rows.pop(entity_id, None) is not None


# ======================================================================
class InMemoryVenueService(IVenueService):
    def __init__(self) -> None:
        self._store = _Store("venue_id")

    def get_venue_by_id(self, venue_id: int) -> Venue | None:
        return self._store.get(venue_id)

    def get_all_venues(self) -> list[Venue]:
        return self._store.all()

    def add_venue(self, venue_data: Venue) -> Venue:
        if not venue_data.venue_name.strip():                  # business validation before saving
            raise ValueError("Venue name is required")
        return self._store.add(venue_data)

    def update_venue(self, venue_data: Venue) -> bool:
        return self._store.update(venue_data)

    def delete_venue(self, venue_id: int) -> bool:
        return self._store.delete(venue_id)


# ======================================================================
class InMemoryEventService(IEventService):
    def __init__(self) -> None:
        self._store = _Store("event_id")

    @staticmethod
    def _not_found(event_id: int) -> EventNotFoundError:
        return EventNotFoundError(f"Event with id {event_id} was not found", event_id)

    def get_event_by_id(self, event_id: int) -> Event:
        event = self._store.get(event_id)
        if event is None:
            raise self._not_found(event_id)
        return event

    def get_all_events(self) -> list[Event]:
        return self._store.all()

    def add_event(self, event_data: Event) -> Event:
        if not event_data.event_name.strip():
            raise ValueError("Event name is required")
        return self._store.add(event_data)

    def update_event(self, event_data: Event) -> bool:
        self.get_event_by_id(event_data.event_id)              # raises EventNotFoundError
        return self._store.update(event_data)

    def delete_event(self, event_id: int) -> bool:
        self.get_event_by_id(event_id)                         # raises EventNotFoundError
        return self._store.delete(event_id)

    def cancel_event(self, event_id: int) -> Event:
        event = self.get_event_by_id(event_id)
        event.cancel()                                         # may raise EventCancellationError
        return event

    def get_remaining_capacity(self, event_id: int) -> int:
        return self.get_event_by_id(event_id).get_remaining_capacity()


# ======================================================================
class InMemoryAttendeeService(IAttendeeService):
    def __init__(self) -> None:
        self._store = _Store("attendee_id")
        self._lock = threading.RLock()

    def get_attendee_by_id(self, attendee_id: int) -> Attendee | None:
        return self._store.get(attendee_id)

    def get_all_attendees(self) -> list[Attendee]:
        return self._store.all()

    def _ensure_unique_email(self, email: str, ignore_id: int | None) -> None:
        wanted = email.strip().lower()
        for existing in self._store.all():
            if existing.attendee_id != ignore_id and existing.email.lower() == wanted:
                raise DuplicateAttendeeError(
                    f"An attendee with email '{email}' is already registered "
                    f"(attendee #{existing.attendee_id})", email)

    def register_attendee(self, attendee_data: Attendee) -> Attendee:
        if not attendee_data.first_name.strip() or not attendee_data.last_name.strip():
            raise ValueError("First name and last name are required")
        if not attendee_data.email:
            raise ValueError("Email is required")
        with self._lock:                                       # check + save must be one atomic step
            self._ensure_unique_email(attendee_data.email, ignore_id=None)
            return self._store.add(attendee_data)

    def add_attendee(self, attendee_data: Attendee) -> Attendee:
        return self.register_attendee(attendee_data)

    def update_attendee(self, attendee_data: Attendee) -> bool:
        with self._lock:
            if self._store.get(attendee_data.attendee_id) is None:
                return False
            self._ensure_unique_email(attendee_data.email, ignore_id=attendee_data.attendee_id)
            return self._store.update(attendee_data)

    def delete_attendee(self, attendee_id: int) -> bool:
        return self._store.delete(attendee_id)


# ======================================================================
class InMemoryTicketService(ITicketService):
    """Talks to events and attendees ONLY through their interfaces."""

    def __init__(self, event_service: IEventService, attendee_service: IAttendeeService) -> None:
        self._store = _Store("ticket_id")
        self._events = event_service
        self._attendees = attendee_service
        self._lock = threading.RLock()

    def _validate(self, ticket: Ticket) -> None:
        if ticket.price < 0:
            raise InvalidTicketPriceError(f"Ticket price cannot be negative (got {ticket.price})", ticket.price)
        if ticket.event is None or ticket.attendee is None:
            raise ValueError("A ticket needs an event and an attendee")
        self._events.get_event_by_id(ticket.event.event_id)    # raises EventNotFoundError
        if self._attendees.get_attendee_by_id(ticket.attendee.attendee_id) is None:
            raise ValueError(f"Attendee #{ticket.attendee.attendee_id} does not exist")

    def get_ticket_by_id(self, ticket_id: int) -> Ticket | None:
        return self._store.get(ticket_id)

    def get_all_tickets(self) -> list[Ticket]:
        return self._store.all()

    def add_ticket(self, ticket_data: Ticket) -> Ticket:
        self._validate(ticket_data)
        return self._store.add(ticket_data)

    def update_ticket(self, ticket_data: Ticket) -> bool:
        return self._store.update(ticket_data)

    def delete_ticket(self, ticket_id: int) -> bool:
        return self._store.delete(ticket_id)

    def purchase_ticket(self, ticket_data: Ticket) -> Ticket:
        self._validate(ticket_data)
        event = ticket_data.event
        if event.status != Event.SCHEDULED:
            raise ValueError(f"Tickets can only be sold for Scheduled events "
                             f"('{event.event_name}' is {event.status})")
        with self._lock:      # capacity check + counter update + save happen as ONE protected step
            ticket_data.attendee.purchase_ticket(ticket_data)  # may raise VenueCapacityExceededError
            return self._store.add(ticket_data)

    def refund_ticket(self, ticket_id: int) -> Decimal:
        ticket = self._store.get(ticket_id)
        if ticket is None:
            raise ValueError(f"Ticket #{ticket_id} not found")
        return ticket.refund()


# ======================================================================
class InMemoryVendorService(IVendorService):
    def __init__(self) -> None:
        self._store = _Store("vendor_id")

    def get_vendor_by_id(self, vendor_id: int) -> Vendor | None:
        return self._store.get(vendor_id)

    def get_all_vendors(self) -> list[Vendor]:
        return self._store.all()

    def add_vendor(self, vendor_data: Vendor) -> Vendor:
        if not vendor_data.vendor_name.strip():
            raise ValueError("Vendor name is required")
        return self._store.add(vendor_data)

    def update_vendor(self, vendor_data: Vendor) -> bool:
        return self._store.update(vendor_data)

    def delete_vendor(self, vendor_id: int) -> bool:
        return self._store.delete(vendor_id)

    def is_vendor_available(self, vendor_id: int, on_date: date | datetime) -> bool:
        vendor = self._store.get(vendor_id)
        if vendor is None:
            raise ValueError(f"Vendor #{vendor_id} not found")
        return vendor.is_available(on_date)


# ======================================================================
class InMemoryVendorBookingService(IVendorBookingService):
    def __init__(self, event_service: IEventService, vendor_service: IVendorService) -> None:
        self._store = _Store("booking_id")
        self._events = event_service
        self._vendors = vendor_service
        self._lock = threading.RLock()

    def _resolve(self, booking: VendorBooking):
        """Check that the event and vendor exist; return the stored objects."""
        if booking.event is None or booking.vendor is None:
            raise ValueError("A booking needs both an event and a vendor")
        event = self._events.get_event_by_id(booking.event.event_id)     # raises EventNotFoundError
        vendor = self._vendors.get_vendor_by_id(booking.vendor.vendor_id)
        if vendor is None:
            raise ValueError(f"Vendor #{booking.vendor.vendor_id} not found")
        return event, vendor

    def get_vendor_booking_by_id(self, vendor_booking_id: int) -> VendorBooking | None:
        return self._store.get(vendor_booking_id)

    def get_all_vendor_bookings(self) -> list[VendorBooking]:
        return self._store.all()

    def add_vendor_booking(self, vendor_booking_data: VendorBooking) -> VendorBooking:
        self._resolve(vendor_booking_data)
        return self._store.add(vendor_booking_data)

    def update_vendor_booking(self, vendor_booking_data: VendorBooking) -> bool:
        return self._store.update(vendor_booking_data)

    def delete_vendor_booking(self, vendor_booking_id: int) -> bool:
        return self._store.delete(vendor_booking_id)

    def book_vendor(self, vendor_booking_data: VendorBooking) -> VendorBooking:
        booking = vendor_booking_data
        event, vendor = self._resolve(booking)
        if event.status == Event.CANCELLED:
            raise ValueError(f"Cannot book vendors for cancelled event '{event.event_name}'")
        booking.event = event                  # always work with the stored objects
        booking.vendor = vendor
        with self._lock:
            booking.confirm()                  # may raise VendorDoubleBookingError
            return self._store.add(booking)