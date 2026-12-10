class DuplicateAttendeeError(Exception):
    """Raised when registering an attendee whose email is already on file."""

    def __init__(self, message: str = "Attendee already registered", email: str | None = None):
        super().__init__(message)
        self.email = email