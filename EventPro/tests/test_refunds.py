from decimal import Decimal

import pytest

from entity.general_admission_ticket import GeneralAdmissionTicket
from exception.refund_processing_error import RefundProcessingError
from main.demo_support import FlakyRefundGateway, build_context
from tests.factories import make_attendee, make_event


def test_tc05_bulk_refund_continues_after_failures_and_summarises():
    ctx = build_context(gateway=FlakyRefundGateway())
    summary = ctx.refund_service.process_bulk_refund(11)          # event 11 is Cancelled
    assert summary.total_tickets == 20
    assert summary.succeeded == 16 and summary.failed == 4        # the batch was NOT aborted
    assert sorted(ticket_id for ticket_id, _ in summary.failures) == [10, 70, 130, 190]
    assert summary.retried == 6
    assert summary.amount_refunded == Decimal("33600.00")
    assert summary.amount_pending == Decimal("23000.00")
    assert any("giving up" in line for line in summary.log)       # failures were logged


def test_tc05_all_refunds_succeed_with_a_healthy_gateway():
    summary = build_context().refund_service.process_bulk_refund(11)
    assert summary.succeeded == 20 and summary.failed == 0


def test_tc05_bulk_refund_refuses_an_event_that_is_not_cancelled():
    with pytest.raises(ValueError, match="not cancelled"):
        build_context().refund_service.process_bulk_refund(1)


def test_tc05_gateway_rejection_raises_refund_processing_error():
    ticket = GeneralAdmissionTicket(10, make_event(), make_attendee(), 100)
    with pytest.raises(RefundProcessingError, match="permanently rejected") as info:
        FlakyRefundGateway()(ticket, 1)
    assert info.value.ticket_id == 10


def test_tc05_timeout_fails_on_first_attempt_only():
    ticket = GeneralAdmissionTicket(7, make_event(), make_attendee(), 100)
    gateway = FlakyRefundGateway()
    with pytest.raises(RefundProcessingError, match="timeout"):
        gateway(ticket, 1)
    gateway(ticket, 2)                                            # second attempt: no error