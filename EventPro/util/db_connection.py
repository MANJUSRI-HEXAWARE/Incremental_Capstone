from __future__ import annotations

import threading

import pyodbc

from exception.database_operation_error import DatabaseOperationError
from util.property_util import PropertyUtil


class DBConnection:
    """Holds ONE shared connection (static variable) and hands it out."""

    connection = None                    # static variable required by the case study
    _lock = threading.Lock()

    @staticmethod
    def get_connection():
        with DBConnection._lock:
            if DBConnection.connection is None:
                connection_string = PropertyUtil.get_property_string()
                try:
                    DBConnection.connection = pyodbc.connect(connection_string, timeout=5)
                except pyodbc.Error as e:
                    raise DatabaseOperationError(
                        "Could not connect to SQL Server. Check db.properties, that SQL Server is "
                        "running, and that the ODBC driver name is correct "
                        f"(installed drivers: {pyodbc.drivers()}). Details: {e.args[-1] if e.args else e}"
                    ) from e
            return DBConnection.connection

    @staticmethod
    def close_connection() -> None:
        """Close the connection when the work is finished."""
        with DBConnection._lock:
            if DBConnection.connection is not None:
                try:
                    DBConnection.connection.close()
                except pyodbc.Error:
                    pass
                DBConnection.connection = None