class DatabaseOperationError(Exception):
    """Wraps a low-level database (pyodbc) error so the rest of the app never sees pyodbc.

    error_number is the SQL Server error code (2627 = duplicate key, 547 = foreign key), if known.
    The original error is kept as __cause__ (raise ... from e).
    """

    def __init__(self, message: str = "A database operation failed", error_number: int | None = None):
        super().__init__(message)
        self.error_number = error_number