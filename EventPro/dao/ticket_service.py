from __future__ import annotations

from decimal import Decimal

from dao.database_context import DatabaseContext
from dao.i_attendee_service import IAttendeeService
from dao.i_event_service import IEventService
from dao.i_ticket_service import ITicketService
from entity.event import Event
from entity.general_admission_ticket import GeneralAdmissionTicket
from entity.ticket import Ticket
from entity.vip_ticket import VipTicket
from exception.venue_capacity_exceeded_error import VenueCapacityExceededError

# Atomic seat reservation: the row is only updated if a seat is still free.
_RESERVE_SEAT_SQL = (
    "UPDATE e SET e.TicketsSold = e.TicketsSold + 1 "
    "FROM Event e JOIN Venue v ON v.VenueID = e.VenueID "
    "WHERE e.EventID = ? AND e.Status = 'Scheduled' AND e.TicketsSold < v.Capacity")

_INSERT_SQL = (
    "INSERT INTO Ticket (EventID, AttendeeID, TicketType, Price, PurchaseDate, IsRefunded) "
    "OUTPUT INSERTED.TicketID VALUES (?, ?, ?, ?, ?, ?)")


class TicketService(ITicketService):
    connection = None

    _SELECT = ("SELECT TicketID, EventID, AttendeeID, TicketType, Price, PurchaseDate, IsRefunded "
               "FROM Ticket")
    # TicketType text in the database -> class (so no if/else on types is needed)
    _CLASS_BY_TYPE = {"VIP": VipTicket, "GeneralAdmission": GeneralAdmissionTicket}

    def __init__(self, event_service: IEventService, attendee_service: IAttendeeService,
                 context: DatabaseContext | None = None) -> None:
        self._events = event_service              # talks to other services only via interfaces
        self._attendees = attendee_service
        self._db = context if context is not None else DatabaseContext()
        TicketService.connection = self._db.connection

    @classmethod
    def _build(cls, row, event, attendee) -> Ticket:
        """Row order: TicketID, EventID, AttendeeID, TicketType, Price, PurchaseDate, IsRefunded."""
        ticket_class = cls._CLASS_BY_TYPE.get(row[3], GeneralAdmissionTicket)
        ticket = ticket_class(row[0], event, attendee, row[4], purchase_date=row[5])
        if row[6]:
            ticket.refund()                       # marks the object as refunded (matches the database)
        return ticket

    def _check_references(self, ticket: Ticket):
        """Make sure the event and attendee exist; return the stored objects."""
        if ticket.event is None or ticket.attendee is None:
            raise ValueError("A ticket needs an event and an attendee")
        event = self._events.get_event_by_id(ticket.event.event_id)        # EventNotFoundError
        attendee = self._attendees.get_attendee_by_id(ticket.attendee.attendee_id)
        if attendee is None:
            raise ValueError(f"Attendee #{ticket.attendee.attendee_id} does not exist")
        return event, attendee

    @staticmethod
    def _params(ticket: Ticket) -> tuple:
        return (ticket.event.event_id, ticket.attendee.attendee_id, ticket.ticket_type,
                ticket.price, ticket.purchase_date, 1 if ticket.is_refunded else 0)

    def get_ticket_by_id(self, ticket_id: int) -> Ticket | None:
        row = self._db.fetch_one(self._SELECT + " WHERE TicketID = ?", (ticket_id,))
        if row is None:
            return None
        return self._build(row, self._events.get_event_by_id(row[1]),
                           self._attendees.get_attendee_by_id(row[2]))

    def get_all_tickets(self) -> list[Ticket]:
        events = {e.event_id: e for e in self._events.get_all_events()}
        attendees = {a.attendee_id: a for a in self._attendees.get_all_attendees()}
        rows = self._db.fetch_all(self._SELECT + " ORDER BY TicketID")
        return [self._build(r, events[r[1]], attendees[r[2]]) for r in rows]

    def add_ticket(self, ticket_data: Ticket) -> Ticket:
        self._check_references(ticket_data)
        ticket_data.ticket_id = self._db.insert(_INSERT_SQL, self._params(ticket_data))
        return ticket_data

    def update_ticket(self, ticket_data: Ticket) -> bool:
        self._check_references(ticket_data)
        changed = self._db.execute(
            "UPDATE Ticket SET EventID = ?, AttendeeID = ?, TicketType = ?, Price = ?, "
            "PurchaseDate = ?, IsRefunded = ? WHERE TicketID = ?",
            self._params(ticket_data) + (ticket_data.ticket_id,))
        return changed > 0

    def delete_ticket(self, ticket_id: int) -> bool:
        return self._db.execute("DELETE FROM Ticket WHERE TicketID = ?", (ticket_id,)) > 0

    # ---- domain operations ----
    def purchase_ticket(self, ticket_data: Ticket) -> Ticket:
        """Point of sale. Capacity is checked by the entity AND guarded again in the database,
        and the seat count + ticket row are saved in ONE transaction."""
        ticket = ticket_data
        event, attendee = self._check_references(ticket)
        if event.status != Event.SCHEDULED:
            raise ValueError(f"Tickets can only be sold for Scheduled events "
                             f"('{event.event_name}' is {event.status})")
        ticket.event = event                      # use the fresh objects loaded from the database
        ticket.attendee = attendee
        with self._db.transaction():
            attendee.purchase_ticket(ticket)      # business rule: may raise VenueCapacityExceededError
            if self._db.execute(_RESERVE_SEAT_SQL, (event.event_id,)) == 0:
                raise VenueCapacityExceededError(
                    f"Cannot sell ticket: '{event.event_name}' is sold out")
            ticket.ticket_id = self._db.insert(_INSERT_SQL, self._params(ticket))
        return ticket

    def refund_ticket(self, ticket_id: int) -> Decimal:
        with self._db.transaction():
            row = self._db.fetch_one("SELECT Price, IsRefunded FROM Ticket WHERE TicketID = ?",
                                     (ticket_id,))
            if row is None:
                raise ValueError(f"Ticket #{ticket_id} not found")
            if row[1]:
                raise ValueError(f"Ticket #{ticket_id} has already been refunded")
            self._db.execute("UPDATE Ticket SET IsRefunded = 1 WHERE TicketID = ? AND IsRefunded = 0",
                             (ticket_id,))
            return Decimal(str(row[0]))