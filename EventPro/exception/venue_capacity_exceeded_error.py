class VenueCapacityExceededError(Exception):
    """Raised when a ticket sale would push tickets_sold beyond the venue's capacity."""

    def __init__(self, message: str = "Venue capacity exceeded"):
        super().__init__(message)