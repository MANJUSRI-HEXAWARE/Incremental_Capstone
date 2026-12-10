from __future__ import annotations

from dao.refund_service import RefundService, _Outcome
from exception.database_operation_error import DatabaseOperationError
from exception.refund_processing_error import RefundProcessingError


class DbRefundService(RefundService):
    """Same bulk-refund logic as Sprint 3, but every refund is SAVED in the database
    through TicketService.refund_ticket()."""

    def _refund_one(self, ticket) -> _Outcome:
        log: list = []
        for attempt in range(1, self._max_attempts + 1):
            try:
                self._gateway(ticket, attempt)                   # the payment provider may fail
                try:
                    amount = self._tickets.refund_ticket(ticket.ticket_id)
                except (ValueError, DatabaseOperationError) as e:
                    raise RefundProcessingError(
                        f"Ticket #{ticket.ticket_id} could not be refunded: {e}", ticket.ticket_id) from e
                if attempt > 1:
                    log.append(f"ticket #{ticket.ticket_id}: refunded on attempt {attempt}")
                return _Outcome(ticket.ticket_id, True, attempt, amount, log)
            except RefundProcessingError as e:
                action = "retrying" if attempt < self._max_attempts else "giving up"
                log.append(f"ticket #{ticket.ticket_id}: attempt {attempt} failed ({e}) - {action}")
        return _Outcome(ticket.ticket_id, False, self._max_attempts, ticket.price, log)