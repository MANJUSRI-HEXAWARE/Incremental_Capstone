from decimal import Decimal

import pytest

from entity.general_admission_ticket import GeneralAdmissionTicket
from entity.vip_ticket import VipTicket
from exception.invalid_ticket_price_error import InvalidTicketPriceError
from exception.venue_capacity_exceeded_error import VenueCapacityExceededError
from tests.factories import make_attendee, make_event


# ------------------------------------------------------------------ TC01
def test_tc01_sell_up_to_capacity_then_one_more():
    event = make_event(capacity=3)
    buyer = make_attendee()
    for n in range(1, 4):
        buyer.purchase_ticket(GeneralAdmissionTicket(n, event, buyer, 100))
    assert event.tickets_sold == 3
    with pytest.raises(VenueCapacityExceededError):
        buyer.purchase_ticket(GeneralAdmissionTicket(4, event, buyer, 100))
    assert event.tickets_sold == 3                       # the rejected sale was not counted


def test_tc01_error_type_and_message_together():
    event = make_event(capacity=1, name="Tiny Show")
    buyer = make_attendee()
    buyer.purchase_ticket(GeneralAdmissionTicket(1, event, buyer, 100))
    with pytest.raises(VenueCapacityExceededError, match=r"'Tiny Show' is sold out \(1/1 tickets sold\)"):
        buyer.purchase_ticket(GeneralAdmissionTicket(2, event, buyer, 100))


@pytest.mark.parametrize("capacity", [1, 2, 10])
def test_tc01_capacity_boundary(capacity):
    event = make_event(capacity=capacity)
    buyer = make_attendee()
    for n in range(capacity):                            # exactly 'capacity' sales are accepted
        buyer.purchase_ticket(GeneralAdmissionTicket(n + 1, event, buyer, 50))
    assert event.get_remaining_capacity() == 0
    with pytest.raises(VenueCapacityExceededError):      # one more is rejected
        buyer.purchase_ticket(GeneralAdmissionTicket(capacity + 1, event, buyer, 50))


def test_tc01_valid_sale_does_not_raise():
    event = make_event(capacity=5)
    buyer = make_attendee()
    buyer.purchase_ticket(GeneralAdmissionTicket(1, event, buyer, 100))
    assert event.tickets_sold == 1


# ------------------------------------------------------------------ TC02
@pytest.mark.parametrize("bad_price", [-0.01, -1, -250, "-5.50"])
def test_tc02_negative_price_raises(bad_price):
    with pytest.raises(InvalidTicketPriceError, match="cannot be negative"):
        GeneralAdmissionTicket(1, make_event(), make_attendee(), bad_price)


def test_tc02_zero_price_is_accepted():
    ticket = GeneralAdmissionTicket(1, make_event(), make_attendee(), 0)
    assert ticket.price == Decimal("0.00")


def test_tc02_vip_ticket_rejects_negative_price_too():
    with pytest.raises(InvalidTicketPriceError):
        VipTicket(1, make_event(), make_attendee(), -10)


def test_tc02_setter_rejects_negative_price_and_keeps_old_value():
    ticket = GeneralAdmissionTicket(1, make_event(), make_attendee(), 100)
    with pytest.raises(InvalidTicketPriceError):
        ticket.price = -1
    assert ticket.price == Decimal("100.00")


def test_tc02_error_carries_the_offending_price():
    with pytest.raises(InvalidTicketPriceError) as info:
        GeneralAdmissionTicket(1, make_event(), make_attendee(), -250)
    assert info.value.price == Decimal("-250.00")