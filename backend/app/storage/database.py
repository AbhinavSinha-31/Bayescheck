"""SQLite store for workspace metadata.

It holds descriptions of datasets and analyses, never the data values themselves.
"""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from app.core.exceptions import StorageUnavailableError

SCHEMA_VERSION = 1

_SCHEMA = """
CREATE TABLE datasets (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    rows INTEGER NOT NULL CHECK (rows >= 0),
    columns INTEGER NOT NULL CHECK (columns >= 0),
    missing_cells INTEGER NOT NULL CHECK (missing_cells >= 0),
    status TEXT NOT NULL CHECK (status IN ('processing', 'ready', 'failed')),
    uploaded_at TEXT NOT NULL
);
CREATE TABLE analyses (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    method TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending', 'completed', 'failed')),
    created_at TEXT NOT NULL
);
"""


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path

    def initialise(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version == SCHEMA_VERSION:
                return
            if version != 0:
                raise StorageUnavailableError(
                    f"The workspace database has schema version {version}, but this release "
                    f"needs version {SCHEMA_VERSION}."
                )
            connection.executescript(
                f"BEGIN;{_SCHEMA}PRAGMA user_version = {SCHEMA_VERSION};COMMIT;"
            )

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """Open a connection that commits on success, rolls back on error, and always closes."""
        try:
            connection = sqlite3.connect(self.path, timeout=5)
        except sqlite3.Error as exc:
            raise StorageUnavailableError("The workspace database cannot be opened.") from exc
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        except sqlite3.Error as exc:
            raise StorageUnavailableError("The workspace database cannot be used.") from exc
        finally:
            connection.close()

    def check(self) -> None:
        """Raise ``StorageUnavailableError`` unless the workspace tables can be read."""
        with self.connect() as connection:
            connection.execute("SELECT 1 FROM datasets LIMIT 1")
            connection.execute("SELECT 1 FROM analyses LIMIT 1")
