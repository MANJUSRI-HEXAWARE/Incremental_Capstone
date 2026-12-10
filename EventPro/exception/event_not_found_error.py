class EventNotFoundError(Exception):
    """Raised when an event id does not exist."""

    def __init__(self, message: str = "Event not found", event_id: int | None = None):
        super().__init__(message)
        self.event_id = event_id