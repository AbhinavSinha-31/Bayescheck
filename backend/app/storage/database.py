"""SQLite store for workspace metadata.

It holds descriptions of datasets and analyses, never the data values themselves.
"""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from app.core.exceptions import StorageUnavailableError

# Each entry upgrades a database by one version. Released entries must never change.
_MIGRATIONS = (
    """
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
""",
    """
CREATE TABLE dataset_files (
    dataset_id TEXT PRIMARY KEY REFERENCES datasets (id) ON DELETE CASCADE,
    format TEXT NOT NULL,
    size_bytes INTEGER NOT NULL CHECK (size_bytes >= 0),
    sha256 TEXT NOT NULL,
    encoding TEXT NOT NULL,
    delimiter TEXT,
    sheet INTEGER,
    warnings_json TEXT NOT NULL
);
""",
    # Workbooks have no text encoding. SQLite can only drop NOT NULL by copying the table.
    """
CREATE TABLE new_dataset_files (
    dataset_id TEXT PRIMARY KEY REFERENCES datasets (id) ON DELETE CASCADE,
    format TEXT NOT NULL,
    size_bytes INTEGER NOT NULL CHECK (size_bytes >= 0),
    sha256 TEXT NOT NULL,
    encoding TEXT,
    delimiter TEXT,
    sheet INTEGER,
    sheet_name TEXT,
    warnings_json TEXT NOT NULL
);
INSERT INTO new_dataset_files
    (dataset_id, format, size_bytes, sha256, encoding, delimiter, sheet, warnings_json)
    SELECT dataset_id, format, size_bytes, sha256, encoding, delimiter, sheet, warnings_json
    FROM dataset_files;
DROP TABLE dataset_files;
ALTER TABLE new_dataset_files RENAME TO dataset_files;
""",
)
SCHEMA_VERSION = len(_MIGRATIONS)


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path

    def initialise(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version == SCHEMA_VERSION:
                return
            if not 0 <= version < SCHEMA_VERSION:
                raise StorageUnavailableError(
                    f"The workspace database has schema version {version}, but this release "
                    f"needs version {SCHEMA_VERSION}."
                )
            # One transaction: a failure leaves the database at its previous version.
            steps = "".join(_MIGRATIONS[version:])
            connection.executescript(f"BEGIN;{steps}PRAGMA user_version = {SCHEMA_VERSION};COMMIT;")

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """Open a connection that commits on success, rolls back on error, and always closes."""
        try:
            connection = sqlite3.connect(self.path, timeout=5)
        except sqlite3.Error as exc:
            raise StorageUnavailableError("The workspace database cannot be opened.") from exc
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys = ON")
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
