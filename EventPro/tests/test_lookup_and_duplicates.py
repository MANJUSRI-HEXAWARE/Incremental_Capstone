from unittest.mock import MagicMock

import pytest

from dao.event_service import EventService
from dao.in_memory_services import InMemoryAttendeeService, InMemoryEventService
from entity.attendee import Attendee
from exception.duplicate_attendee_error import DuplicateAttendeeError
from exception.event_not_found_error import EventNotFoundError
from tests.factories import make_event


# ------------------------------------------------------------------ TC06
def test_tc06_second_attendee_with_same_email_is_rejected():
    service = InMemoryAttendeeService()
    service.register_attendee(Attendee(0, "Aarav", "Sharma", "aarav@example.com"))
    with pytest.raises(DuplicateAttendeeError, match="already registered") as info:
        service.register_attendee(Attendee(0, "Other", "Person", "AARAV@example.com"))
    assert info.value.email == "AARAV@example.com"        # the email check ignores upper/lower case


def test_tc06_different_email_is_accepted():
    service = InMemoryAttendeeService()
    service.register_attendee(Attendee(0, "Aarav", "Sharma", "aarav@example.com"))
    saved = service.register_attendee(Attendee(0, "Diya", "Patel", "diya@example.com"))
    assert saved.attendee_id == 2


def test_tc06_a_person_can_keep_their_own_email_when_updated():
    service = InMemoryAttendeeService()
    person = service.register_attendee(Attendee(0, "Aarav", "Sharma", "aarav@example.com"))
    person.last_name = "Updated"
    assert service.update_attendee(person) is True


# ------------------------------------------------------------------ TC07
def test_tc07_unknown_event_id_raises_with_correct_message():
    with pytest.raises(EventNotFoundError, match="Event with id 999 was not found") as info:
        InMemoryEventService().get_event_by_id(999)
    assert info.value.event_id == 999


def test_tc07_existing_event_does_not_raise():
    service = InMemoryEventService()
    service.add_event(make_event(event_id=0, name="Real Show"))
    assert service.get_event_by_id(1).event_name == "Real Show"


def test_tc07_database_service_raises_when_no_row_is_found():
    db = MagicMock()
    db.fetch_one.return_value = None                      # "the database has no such row"
    with pytest.raises(EventNotFoundError, match="Event with id 999 was not found"):
        EventService(db).get_event_by_id(999)