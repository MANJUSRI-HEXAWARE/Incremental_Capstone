from __future__ import annotations

from dao.database_context import DatabaseContext, raise_if_foreign_key
from dao.i_venue_service import IVenueService
from dao.row_mappers import to_venue
from entity.venue import Venue
from exception.database_operation_error import DatabaseOperationError


class VenueService(IVenueService):
    connection = None        # class-level (static) variable, assigned in the constructor

    _SELECT = "SELECT VenueID, VenueName, City, Capacity FROM Venue"

    def __init__(self, context: DatabaseContext | None = None) -> None:
        self._db = context if context is not None else DatabaseContext()
        VenueService.connection = self._db.connection

    @staticmethod
    def _validate(venue: Venue) -> None:
        if not venue.venue_name.strip():
            raise ValueError("Venue name is required")
        if not venue.city.strip():
            raise ValueError("Venue city is required")

    def get_venue_by_id(self, venue_id: int) -> Venue | None:
        row = self._db.fetch_one(self._SELECT + " WHERE VenueID = ?", (venue_id,))
        return to_venue(row) if row is not None else None

    def get_all_venues(self) -> list[Venue]:
        return [to_venue(r) for r in self._db.fetch_all(self._SELECT + " ORDER BY VenueID")]

    def add_venue(self, venue_data: Venue) -> Venue:
        self._validate(venue_data)
        venue_data.venue_id = self._db.insert(
            "INSERT INTO Venue (VenueName, City, Capacity) OUTPUT INSERTED.VenueID VALUES (?, ?, ?)",
            (venue_data.venue_name, venue_data.city, venue_data.capacity))
        return venue_data

    def update_venue(self, venue_data: Venue) -> bool:
        self._validate(venue_data)
        changed = self._db.execute(
            "UPDATE Venue SET VenueName = ?, City = ?, Capacity = ? WHERE VenueID = ?",
            (venue_data.venue_name, venue_data.city, venue_data.capacity, venue_data.venue_id))
        return changed > 0

    def delete_venue(self, venue_id: int) -> bool:
        try:
            return self._db.execute("DELETE FROM Venue WHERE VenueID = ?", (venue_id,)) > 0
        except DatabaseOperationError as e:
            raise_if_foreign_key(e, f"Cannot delete venue #{venue_id}: events still refer to it")
            raise