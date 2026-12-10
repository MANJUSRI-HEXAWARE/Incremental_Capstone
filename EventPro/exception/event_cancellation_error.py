class EventCancellationError(Exception):
    """Raised when cancelling an event that already occurred or is already cancelled."""

    def __init__(self, message: str = "Event cannot be cancelled", current_status: str | None = None):
        super().__init__(message)
        self.current_status = current_status    # status of the event when cancellation failed