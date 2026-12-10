from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from entity.ticket import Ticket

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class Attendee:
    """A person who buys tickets. An Attendee HAS-MANY Tickets (composition)."""

    def __init__(self, attendee_id: int = 0, first_name: str = "", last_name: str = "", email: str = ""):
        self._attendee_id = attendee_id
        self._first_name = first_name
        self._last_name = last_name
        self._email = ""
        self._tickets: list[Ticket] = []
        if email:                          # an empty default email is allowed only for the default constructor
            self.email = email             # otherwise validated by the setter

    # ---- getters / setters ----
    @property
    def attendee_id(self) -> int:
        return self._attendee_id

    @attendee_id.setter
    def attendee_id(self, value: int) -> None:
        self._attendee_id = value

    @property
    def first_name(self) -> str:
        return self._first_name

    @first_name.setter
    def first_name(self, value: str) -> None:
        self._first_name = value

    @property
    def last_name(self) -> str:
        return self._last_name

    @last_name.setter
    def last_name(self, value: str) -> None:
        self._last_name = value

    @property
    def email(self) -> str:
        return self._email

    @email.setter
    def email(self, value: str) -> None:
        value = value.strip() if isinstance(value, str) else value
        if not isinstance(value, str) or not _EMAIL_PATTERN.match(value):
            raise ValueError(f"Invalid email address: {value!r}")
        self._email = value

    @property
    def tickets(self) -> list:
        """A COPY of the ticket list, so outside code cannot change it directly."""
        return list(self._tickets)

    # ---- domain behaviour ----
    def purchase_ticket(self, ticket: Ticket) -> None:
        """Buy a ticket: the event counts the sale (may raise VenueCapacityExceededError),
        and only then does the attendee keep the ticket."""
        if ticket is None:
            raise ValueError("ticket is required")
        if ticket.attendee is not self:
            raise ValueError("This ticket was issued to a different attendee")
        if ticket.event is None:
            raise ValueError("This ticket has no event")
        if ticket in self._tickets:
            raise ValueError(f"Ticket #{ticket.ticket_id} was already purchased")
        ticket.event.sell_ticket(ticket)
        self._tickets.append(ticket)

    def __str__(self) -> str:
        return (f"Attendee #{self._attendee_id}: {self._first_name} {self._last_name} "
                f"<{self._email}> ({len(self._tickets)} tickets)")