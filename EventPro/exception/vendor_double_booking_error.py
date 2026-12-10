class VendorDoubleBookingError(Exception):
    """Raised when a vendor is booked for two events on the same date."""

    def __init__(self, message: str = "Vendor is already booked on that date",
                 conflicting_event: str | None = None):
        super().__init__(message)
        self.conflicting_event = conflicting_event   # name of the event already holding the date