"""Turn database rows (tuples) into entity objects. No SQL here."""
from entity.attendee import Attendee
from entity.event import Event
from entity.vendor import Vendor
from entity.venue import Venue


def to_venue(row) -> Venue:
    return Venue(row[0], row[1], row[2], row[3])


def to_event(row) -> Event:
    """Row order: EventID, EventName, EventDate, TicketsSold, Status, VenueID, VenueName, City, Capacity."""
    venue = Venue(row[5], row[6], row[7], row[8])
    return Event(row[0], row[1], venue, row[2], row[3], row[4])


def to_attendee(row) -> Attendee:
    return Attendee(row[0], row[1], row[2], row[3])


def to_vendor(row) -> Vendor:
    return Vendor(row[0], row[1], row[2])