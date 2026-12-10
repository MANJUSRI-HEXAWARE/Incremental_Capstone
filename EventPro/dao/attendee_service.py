from __future__ import annotations

from dao.database_context import UNIQUE_VIOLATIONS, DatabaseContext, raise_if_foreign_key
from dao.i_attendee_service import IAttendeeService
from dao.row_mappers import to_attendee
from entity.attendee import Attendee
from exception.database_operation_error import DatabaseOperationError
from exception.duplicate_attendee_error import DuplicateAttendeeError


class AttendeeService(IAttendeeService):
    connection = None

    _SELECT = "SELECT AttendeeID, FirstName, LastName, Email FROM Attendee"

    def __init__(self, context: DatabaseContext | None = None) -> None:
        self._db = context if context is not None else DatabaseContext()
        AttendeeService.connection = self._db.connection

    @staticmethod
    def _validate(attendee: Attendee) -> None:
        if not attendee.first_name.strip() or not attendee.last_name.strip():
            raise ValueError("First name and last name are required")
        if not attendee.email:
            raise ValueError("Email is required")

    def _ensure_unique_email(self, email: str, ignore_id: int | None) -> None:
        row = self._db.fetch_one(
            "SELECT AttendeeID FROM Attendee WHERE LOWER(Email) = LOWER(?) AND AttendeeID <> ?",
            (email, ignore_id or 0))
        if row is not None:
            raise DuplicateAttendeeError(
                f"An attendee with email '{email}' is already registered (attendee #{row[0]})", email)

    def get_attendee_by_id(self, attendee_id: int) -> Attendee | None:
        row = self._db.fetch_one(self._SELECT + " WHERE AttendeeID = ?", (attendee_id,))
        return to_attendee(row) if row is not None else None

    def get_all_attendees(self) -> list[Attendee]:
        return [to_attendee(r) for r in self._db.fetch_all(self._SELECT + " ORDER BY AttendeeID")]

    def register_attendee(self, attendee_data: Attendee) -> Attendee:
        self._validate(attendee_data)
        self._ensure_unique_email(attendee_data.email, None)
        try:
            attendee_data.attendee_id = self._db.insert(
                "INSERT INTO Attendee (FirstName, LastName, Email) "
                "OUTPUT INSERTED.AttendeeID VALUES (?, ?, ?)",
                (attendee_data.first_name, attendee_data.last_name, attendee_data.email))
        except DatabaseOperationError as e:          # two people registering the same email at once
            if e.error_number in UNIQUE_VIOLATIONS:
                raise DuplicateAttendeeError(
                    f"An attendee with email '{attendee_data.email}' is already registered",
                    attendee_data.email) from e
            raise
        return attendee_data

    def add_attendee(self, attendee_data: Attendee) -> Attendee:
        return self.register_attendee(attendee_data)

    def update_attendee(self, attendee_data: Attendee) -> bool:
        if self.get_attendee_by_id(attendee_data.attendee_id) is None:
            return False
        self._validate(attendee_data)
        self._ensure_unique_email(attendee_data.email, attendee_data.attendee_id)
        changed = self._db.execute(
            "UPDATE Attendee SET FirstName = ?, LastName = ?, Email = ? WHERE AttendeeID = ?",
            (attendee_data.first_name, attendee_data.last_name, attendee_data.email,
             attendee_data.attendee_id))
        return changed > 0

    def delete_attendee(self, attendee_id: int) -> bool:
        try:
            return self._db.execute("DELETE FROM Attendee WHERE AttendeeID = ?", (attendee_id,)) > 0
        except DatabaseOperationError as e:
            raise_if_foreign_key(e, f"Cannot delete attendee #{attendee_id}: tickets still refer to them")
            raise