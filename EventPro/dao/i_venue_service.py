from __future__ import annotations

from abc import ABC, abstractmethod

from entity.venue import Venue


class IVenueService(ABC):
    """Contract for everything the application can do with venues."""

    @abstractmethod
    def get_venue_by_id(self, venue_id: int) -> Venue | None:
        """Return the venue, or None if it does not exist."""

    @abstractmethod
    def get_all_venues(self) -> list[Venue]:
        """Return every venue."""

    @abstractmethod
    def add_venue(self, venue_data: Venue) -> Venue:
        """Save a new venue and return it with its generated id."""

    @abstractmethod
    def update_venue(self, venue_data: Venue) -> bool:
        """Save changes. True if the venue existed, False otherwise."""

    @abstractmethod
    def delete_venue(self, venue_id: int) -> bool:
        """Delete a venue. True if it existed, False otherwise."""