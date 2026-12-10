from __future__ import annotations

import re
import threading
from contextlib import contextmanager

import pyodbc

from exception.database_operation_error import DatabaseOperationError
from util.db_connection import DBConnection

FK_VIOLATION = 547                  # SQL Server error: foreign key conflict
UNIQUE_VIOLATIONS = (2627, 2601)    # SQL Server errors: duplicate value in a UNIQUE column

_ERROR_NUMBER = re.compile(r"\((\d{3,6})\)")


def raise_if_foreign_key(error: DatabaseOperationError, message: str) -> None:
    """If 'error' is a foreign-key conflict, raise a friendlier error (keeping the cause)."""
    if error.error_number == FK_VIOLATION:
        raise DatabaseOperationError(message, FK_VIOLATION) from error


class DatabaseContext:
    """Runs parameterised SQL on the shared connection.

    - fetch_all / fetch_one : SELECT
    - execute               : INSERT/UPDATE/DELETE, returns the number of rows changed
    - insert                : INSERT ... OUTPUT INSERTED.<id>, returns the new id
    - transaction()         : 'with' block; everything inside is committed together or rolled back
    Every call takes a lock, so several threads can share the one connection safely.
    """

    def __init__(self, connection_provider=None) -> None:
        self._provider = connection_provider or DBConnection.get_connection
        self._lock = threading.RLock()
        self._depth = 0                       # >0 while inside a transaction() block

    @property
    def connection(self):
        return self._provider()

    # ---------------------------------------------------------------- reads
    def fetch_all(self, sql: str, params: tuple = ()) -> list:
        with self._lock:
            cursor = None
            try:
                cursor = self.connection.cursor()
                cursor.execute(sql, *params)
                rows = [tuple(r) for r in cursor.fetchall()]
                self._finish()
                return rows
            except pyodbc.Error as e:
                self._abort()
                raise self._wrap(e) from e
            finally:
                if cursor is not None:
                    cursor.close()

    def fetch_one(self, sql: str, params: tuple = ()):
        with self._lock:
            cursor = None
            try:
                cursor = self.connection.cursor()
                cursor.execute(sql, *params)
                row = cursor.fetchone()
                self._finish()
                return tuple(row) if row is not None else None
            except pyodbc.Error as e:
                self._abort()
                raise self._wrap(e) from e
            finally:
                if cursor is not None:
                    cursor.close()

    # ---------------------------------------------------------------- writes
    def execute(self, sql: str, params: tuple = ()) -> int:
        with self._lock:
            cursor = None
            try:
                cursor = self.connection.cursor()
                cursor.execute(sql, *params)
                changed = cursor.rowcount
                self._finish()
                return changed
            except pyodbc.Error as e:
                self._abort()
                raise self._wrap(e) from e
            finally:
                if cursor is not None:
                    cursor.close()

    def insert(self, sql: str, params: tuple = ()) -> int:
        """Run an INSERT that has an OUTPUT INSERTED.<id> clause and return that new id."""
        with self._lock:
            cursor = None
            try:
                cursor = self.connection.cursor()
                cursor.execute(sql, *params)
                new_id = int(cursor.fetchone()[0])
                self._finish()
                return new_id
            except pyodbc.Error as e:
                self._abort()
                raise self._wrap(e) from e
            finally:
                if cursor is not None:
                    cursor.close()

    # ---------------------------------------------------------------- transactions
    @contextmanager
    def transaction(self):
        """All statements inside the 'with' block succeed together, or none of them is saved."""
        with self._lock:
            outermost = self._depth == 0
            self._depth += 1
            try:
                yield self
            except BaseException:
                self._depth -= 1
                if outermost:
                    self._rollback()
                raise
            else:
                self._depth -= 1
                if outermost:
                    try:
                        self.connection.commit()
                    except pyodbc.Error as e:
                        self._rollback()
                        raise self._wrap(e) from e

    # ---------------------------------------------------------------- internals
    def _finish(self) -> None:
        """Commit right away, unless we are inside a transaction() block."""
        if self._depth == 0:
            self.connection.commit()

    def _abort(self) -> None:
        if self._depth == 0:
            self._rollback()

    def _rollback(self) -> None:
        try:
            self.connection.rollback()
        except Exception:
            pass

    @staticmethod
    def _wrap(error: pyodbc.Error) -> DatabaseOperationError:
        text = str(error.args[-1]) if error.args else str(error)
        match = _ERROR_NUMBER.search(text)
        number = int(match.group(1)) if match else None
        friendly = text.split("[SQL Server]")[-1]
        friendly = re.sub(r"\s*\(\d+\)\s*\(SQL\w+\)\s*$", "", friendly).strip()
        return DatabaseOperationError(f"Database error: {friendly}", number)