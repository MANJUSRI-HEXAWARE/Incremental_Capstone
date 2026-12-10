from __future__ import annotations

from dao.database_context import DatabaseContext, raise_if_foreign_key
from dao.i_event_service import IEventService
from dao.row_mappers import to_event
from entity.event import Event
from exception.database_operation_error import DatabaseOperationError
from exception.event_not_found_error import EventNotFoundError


class EventService(IEventService):
    connection = None

    _SELECT = (
        "SELECT e.EventID, e.EventName, e.EventDate, e.TicketsSold, e.Status, "
        "       v.VenueID, v.VenueName, v.City, v.Capacity "
        "FROM Event e JOIN Venue v ON v.VenueID = e.VenueID")

    def __init__(self, context: DatabaseContext | None = None) -> None:
        self._db = context if context is not None else DatabaseContext()
        EventService.connection = self._db.connection

    def _validate(self, event: Event) -> None:
        if not event.event_name.strip():
            raise ValueError("Event name is required")
        venue_id = event.venue.venue_id
        if self._db.fetch_one("SELECT 1 FROM Venue WHERE VenueID = ?", (venue_id,)) is None:
            raise ValueError(f"Venue #{venue_id} does not exist")

    def get_event_by_id(self, event_id: int) -> Event:
        row = self._db.fetch_one(self._SELECT + " WHERE e.EventID = ?", (event_id,))
        if row is None:
            raise EventNotFoundError(f"Event with id {event_id} was not found", event_id)
        return to_event(row)

    def get_all_events(self) -> list[Event]:
        return [to_event(r) for r in self._db.fetch_all(self._SELECT + " ORDER BY e.EventID")]

    def add_event(self, event_data: Event) -> Event:
        self._validate(event_data)
        event_data.event_id = self._db.insert(
            "INSERT INTO Event (EventName, VenueID, EventDate, TicketsSold, Status) "
            "OUTPUT INSERTED.EventID VALUES (?, ?, ?, ?, ?)",
            (event_data.event_name, event_data.venue.venue_id, event_data.event_date,
             event_data.tickets_sold, event_data.status))
        return event_data

    def update_event(self, event_data: Event) -> bool:
        self.get_event_by_id(event_data.event_id)            # raises EventNotFoundError
        self._validate(event_data)
        changed = self._db.execute(
            "UPDATE Event SET EventName = ?, VenueID = ?, EventDate = ?, TicketsSold = ?, Status = ? "
            "WHERE EventID = ?",
            (event_data.event_name, event_data.venue.venue_id, event_data.event_date,
             event_data.tickets_sold, event_data.status, event_data.event_id))
        return changed > 0

    def delete_event(self, event_id: int) -> bool:
        self.get_event_by_id(event_id)                       # raises EventNotFoundError
        try:
            return self._db.execute("DELETE FROM Event WHERE EventID = ?", (event_id,)) > 0
        except DatabaseOperationError as e:
            raise_if_foreign_key(
                e, f"Cannot delete event #{event_id}: tickets or vendor bookings still refer to it")
            raise

    # ---- domain operations ----
    def cancel_event(self, event_id: int) -> Event:
        event = self.get_event_by_id(event_id)
        event.cancel()                                       # may raise EventCancellationError
        self._db.execute("UPDATE Event SET Status = ? WHERE EventID = ?", (event.status, event_id))
        return event

    def get_remaining_capacity(self, event_id: int) -> int:
        return self.get_event_by_id(event_id).get_remaining_capacity()