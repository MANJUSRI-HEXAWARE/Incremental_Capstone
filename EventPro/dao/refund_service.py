from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from decimal import Decimal

from dao.i_event_service import IEventService
from dao.i_refund_service import IRefundService, RefundSummary
from dao.i_ticket_service import ITicketService
from entity.event import Event
from exception.refund_processing_error import RefundProcessingError


def _accept_all(ticket, attempt) -> None:
    """Default 'payment gateway': every refund succeeds."""
    return None


@dataclass
class _Outcome:
    ticket_id: int
    success: bool
    attempts: int
    amount: Decimal
    log: list


class RefundService(IRefundService):
    """Refunds all tickets of a cancelled event concurrently.

    gateway(ticket, attempt) stands for the payment provider: it raises
    RefundProcessingError when the provider fails.
    """

    def __init__(self, event_service: IEventService, ticket_service: ITicketService,
                 gateway=None, max_workers: int = 4, max_attempts: int = 2) -> None:
        self._events = event_service
        self._tickets = ticket_service
        self._gateway = gateway if gateway is not None else _accept_all
        self._max_workers = max_workers
        self._max_attempts = max_attempts

    def process_bulk_refund(self, event_id: int) -> RefundSummary:
        event = self._events.get_event_by_id(event_id)             # raises EventNotFoundError
        if event.status != Event.CANCELLED:
            raise ValueError(f"Event '{event.event_name}' is not cancelled (status: {event.status}); "
                             f"bulk refunds are only for cancelled events")
        tickets = [t for t in self._tickets.get_all_tickets()
                   if t.event is not None and t.event.event_id == event_id and not t.is_refunded]

        outcomes: list = []
        if tickets:
            with ThreadPoolExecutor(max_workers=self._max_workers) as pool:
                futures = [pool.submit(self._refund_one, t) for t in tickets]
                outcomes = [f.result() for f in futures]           # same order as the tickets

        done = [o for o in outcomes if o.success]
        failed = [o for o in outcomes if not o.success]
        return RefundSummary(
            event_id=event.event_id,
            event_name=event.event_name,
            total_tickets=len(tickets),
            succeeded=len(done),
            failed=len(failed),
            retried=sum(1 for o in outcomes if o.attempts > 1),
            total_attempts=sum(o.attempts for o in outcomes),
            amount_refunded=sum((o.amount for o in done), Decimal("0.00")),
            amount_pending=sum((o.amount for o in failed), Decimal("0.00")),
            failures=[(o.ticket_id, o.log[-1]) for o in failed],
            log=[line for o in outcomes for line in o.log],
        )

    def _refund_one(self, ticket) -> _Outcome:
        """Refund ONE ticket with retries. Never raises: failures are returned, not thrown."""
        log: list = []
        for attempt in range(1, self._max_attempts + 1):
            try:
                self._gateway(ticket, attempt)                    # the provider may fail
                try:
                    amount = ticket.refund()
                except ValueError as e:                           # wrap the low-level error
                    raise RefundProcessingError(
                        f"Ticket #{ticket.ticket_id} could not be refunded: {e}", ticket.ticket_id) from e
                if attempt > 1:
                    log.append(f"ticket #{ticket.ticket_id}: refunded on attempt {attempt}")
                return _Outcome(ticket.ticket_id, True, attempt, amount, log)
            except RefundProcessingError as e:
                action = "retrying" if attempt < self._max_attempts else "giving up"
                log.append(f"ticket #{ticket.ticket_id}: attempt {attempt} failed ({e}) - {action}")
        return _Outcome(ticket.ticket_id, False, self._max_attempts, ticket.price, log)