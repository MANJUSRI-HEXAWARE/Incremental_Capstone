class RefundProcessingError(Exception):
    """Raised when refunding one ticket fails (the bulk run catches it per ticket and continues)."""

    def __init__(self, message: str = "Refund could not be processed", ticket_id: int | None = None):
        super().__init__(message)
        self.ticket_id = ticket_id