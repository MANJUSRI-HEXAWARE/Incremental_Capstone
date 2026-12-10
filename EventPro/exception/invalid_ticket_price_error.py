class InvalidTicketPriceError(Exception):
    """Raised when a ticket is created (or changed) with a negative price."""

    def __init__(self, message: str = "Invalid ticket price", price=None):
        super().__init__(message)
        self.price = price          # the offending price, kept for reporting