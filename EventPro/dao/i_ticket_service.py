from __future__ import annotations

from abc import ABC, abstractmethod
from decimal import Decimal

from entity.ticket import Ticket


class ITicketService(ABC):
    """Contract for tickets."""

    @abstractmethod
    def get_ticket_by_id(self, ticket_id: int) -> Ticket | None:
        """Return the ticket, or None if it does not exist."""

    @abstractmethod
    def get_all_tickets(self) -> list[Ticket]:
        """Return every ticket."""

    @abstractmethod
    def add_ticket(self, ticket_data: Ticket) -> Ticket:
        """Save a ticket record WITHOUT changing the event's sold count (raises InvalidTicketPriceError)."""

    @abstractmethod
    def update_ticket(self, ticket_data: Ticket) -> bool:
        """Save changes. True if the ticket existed, False otherwise."""

    @abstractmethod
    def delete_ticket(self, ticket_id: int) -> bool:
        """Delete a ticket. True if it existed, False otherwise."""

    # ---- domain operations ----
    @abstractmethod
    def purchase_ticket(self, ticket_data: Ticket) -> Ticket:
        """Point of sale: check capacity, count the sale and save the ticket
        (raises VenueCapacityExceededError / InvalidTicketPriceError)."""

    @abstractmethod
    def refund_ticket(self, ticket_id: int) -> Decimal:
        """Refund one ticket and return the refunded amount."""