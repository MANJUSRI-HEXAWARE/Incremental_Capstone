from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from decimal import Decimal


@dataclass
class RefundSummary:
    """Result of a bulk refund run."""
    event_id: int
    event_name: str
    total_tickets: int
    succeeded: int
    failed: int
    retried: int                      # tickets that needed more than one attempt
    total_attempts: int               # gateway calls made
    amount_refunded: Decimal
    amount_pending: Decimal           # price of tickets that could not be refunded
    failures: list = field(default_factory=list)   # (ticket_id, reason)
    log: list = field(default_factory=list)        # human-readable log lines


class IRefundService(ABC):
    """Contract for refunding a cancelled event."""

    @abstractmethod
    def process_bulk_refund(self, event_id: int) -> RefundSummary:
        """Refund every ticket of a cancelled event; one failing ticket never stops the batch."""