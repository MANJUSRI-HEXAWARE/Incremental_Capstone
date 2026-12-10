"""Small helpers that build valid objects for the tests."""
from datetime import datetime

from entity.attendee import Attendee
from entity.event import Event
from entity.venue import Venue


def make_event(capacity: int = 3, event_id: int = 1, name: str | None = None, when=None,
               venue: Venue | None = None) -> Event:
    venue = venue or Venue(1, "Test Hall", "Chennai", capacity)
    return Event(event_id, name or f"Show {event_id}", venue, when or datetime(2035, 1, 1, 18, 0))


def make_attendee(attendee_id: int = 1, email: str | None = None) -> Attendee:
    return Attendee(attendee_id, "Asha", "Kumar", email or f"asha{attendee_id}@example.com")