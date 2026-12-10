from __future__ import annotations

from abc import ABC, abstractmethod

from entity.attendee import Attendee


class IAttendeeService(ABC):
    """Contract for attendees."""

    @abstractmethod
    def get_attendee_by_id(self, attendee_id: int) -> Attendee | None:
        """Return the attendee, or None if it does not exist."""

    @abstractmethod
    def get_all_attendees(self) -> list[Attendee]:
        """Return every attendee."""

    @abstractmethod
    def add_attendee(self, attendee_data: Attendee) -> Attendee:
        """Save a new attendee (raises DuplicateAttendeeError for a repeated email)."""

    @abstractmethod
    def update_attendee(self, attendee_data: Attendee) -> bool:
        """Save changes. True if the attendee existed, False otherwise."""

    @abstractmethod
    def delete_attendee(self, attendee_id: int) -> bool:
        """Delete an attendee. True if it existed, False otherwise."""

    # ---- domain operation ----
    @abstractmethod
    def register_attendee(self, attendee_data: Attendee) -> Attendee:
        """Validate and register a new attendee (raises DuplicateAttendeeError)."""