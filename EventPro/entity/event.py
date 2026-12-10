from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from entity.venue import Venue
from exception.event_cancellation_error import EventCancellationError
from exception.venue_capacity_exceeded_error import VenueCapacityExceededError

if TYPE_CHECKING:                       # only for type hints, avoids circular imports
    from entity.ticket import Ticket


class Event:
    """An event held at a Venue (composition: Event HAS-A Venue).

    Rule: tickets_sold can never exceed venue.capacity.
    """

    SCHEDULED = "Scheduled"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"
    VALID_STATUSES = (SCHEDULED, COMPLETED, CANCELLED)

    def __init__(self, event_id: int = 0, event_name: str = "", venue: Venue | None = None,
                 event_date: datetime | None = None, tickets_sold: int = 0,
                 status: str = "Scheduled"):
        self._event_id = event_id
        self._event_name = event_name
        self._venue = Venue()
        self._event_date = datetime.now()
        self._tickets_sold = 0
        self._status = Event.SCHEDULED
        # order matters: venue first, because tickets_sold is checked against its capacity
        self.venue = venue if venue is not None else Venue()
        self.event_date = event_date if event_date is not None else datetime.now()
        self.tickets_sold = tickets_sold
        self.status = status

    # ---- getters / setters ----
    @property
    def event_id(self) -> int:
        return self._event_id

    @event_id.setter
    def event_id(self, value: int) -> None:
        self._event_id = value

    @property
    def event_name(self) -> str:
        return self._event_name

    @event_name.setter
    def event_name(self, value: str) -> None:
        self._event_name = value

    @property
    def venue(self) -> Venue:
        return self._venue

    @venue.setter
    def venue(self, value: Venue) -> None:
        if not isinstance(value, Venue):
            raise ValueError("venue must be a Venue object")
        if self._tickets_sold > value.capacity:
            raise VenueCapacityExceededError(
                f"New venue capacity ({value.capacity}) is smaller than tickets already sold ({self._tickets_sold})")
        self._venue = value

    @property
    def event_date(self) -> datetime:
        return self._event_date

    @event_date.setter
    def event_date(self, value: datetime) -> None:
        if not isinstance(value, datetime):
            raise ValueError("event_date must be a datetime")
        self._event_date = value

    @property
    def tickets_sold(self) -> int:
        return self._tickets_sold

    @tickets_sold.setter
    def tickets_sold(self, value: int) -> None:
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise ValueError("tickets_sold must be a non-negative whole number")
        if value > self._venue.capacity:
            raise VenueCapacityExceededError(
                f"tickets_sold ({value}) cannot exceed venue capacity ({self._venue.capacity})")
        self._tickets_sold = value

    @property
    def status(self) -> str:
        return self._status

    @status.setter
    def status(self, value: str) -> None:
        if value not in Event.VALID_STATUSES:
            raise ValueError(f"status must be one of {Event.VALID_STATUSES}, got {value!r}")
        self._status = value

    # ---- domain behaviour ----
    def sell_ticket(self, ticket: Ticket) -> None:
        """Count one more sold ticket, or raise VenueCapacityExceededError if the venue is full."""
        if ticket is None:
            raise ValueError("ticket is required")
        if ticket.event is not self:
            raise ValueError("This ticket belongs to a different event")
        if not self._venue.has_available_capacity(1, self._tickets_sold):
            raise VenueCapacityExceededError(
                f"Cannot sell ticket: '{self._event_name}' is sold out "
                f"({self._tickets_sold}/{self._venue.capacity} tickets sold)")
        self._tickets_sold += 1

    def cancel(self, now: datetime | None = None) -> None:
        """Cancel the event, or raise EventCancellationError if it already happened / is already cancelled."""
        now = now if now is not None else datetime.now()
        if self._status == Event.CANCELLED:
            raise EventCancellationError(
                f"Event '{self._event_name}' is already cancelled (current status: {self._status})",
                self._status)
        if self._status == Event.COMPLETED or self._event_date < now:
            raise EventCancellationError(
                f"Event '{self._event_name}' has already occurred (current status: {self._status})",
                self._status)
        self._status = Event.CANCELLED

    def get_remaining_capacity(self) -> int:
        return self._venue.capacity - self._tickets_sold

    def __str__(self) -> str:
        return (f"Event #{self._event_id} '{self._event_name}' at {self._venue.venue_name} "
                f"on {self._event_date:%d %b %Y %H:%M} | "
                f"sold {self._tickets_sold}/{self._venue.capacity} | {self._status}")