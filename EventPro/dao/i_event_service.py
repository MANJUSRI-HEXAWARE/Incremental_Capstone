from __future__ import annotations

from abc import ABC, abstractmethod

from entity.event import Event


class IEventService(ABC):
    """Contract for events. Unknown ids raise EventNotFoundError."""

    @abstractmethod
    def get_event_by_id(self, event_id: int) -> Event:
        """Return the event or raise EventNotFoundError."""

    @abstractmethod
    def get_all_events(self) -> list[Event]:
        """Return every event."""

    @abstractmethod
    def add_event(self, event_data: Event) -> Event:
        """Save a new event and return it with its generated id."""

    @abstractmethod
    def update_event(self, event_data: Event) -> bool:
        """Save changes (raises EventNotFoundError if the event does not exist)."""

    @abstractmethod
    def delete_event(self, event_id: int) -> bool:
        """Delete an event (raises EventNotFoundError if it does not exist)."""

    # ---- domain operations ----
    @abstractmethod
    def cancel_event(self, event_id: int) -> Event:
        """Cancel an event (raises EventNotFoundError / EventCancellationError)."""

    @abstractmethod
    def get_remaining_capacity(self, event_id: int) -> int:
        """Seats still available for the event."""