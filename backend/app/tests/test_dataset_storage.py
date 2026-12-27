import asyncio
import logging
import sqlite3
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from starlette.requests import ClientDisconnect

from app.core.exceptions import StorageUnavailableError, UploadInterruptedError
from app.datasets.models import Limits
from app.schemas.dataset import DatasetDetail
from app.services.dataset_service import DatasetService, ReadingChoices
from app.storage import database as database_module
from app.storage.database import SCHEMA_VERSION, Database
from app.storage.dataset_files import DatasetFiles

VERSION_1 = """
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
INSERT INTO datasets VALUES ('d1', 'old.csv', 1, 2, 0, 'ready', '2026-01-01T00:00:00Z');
INSERT INTO analyses VALUES ('a1', 'Old', 'welch_t', 'completed', '2026-01-01T00:00:00Z');
PRAGMA user_version = 1;
"""


@pytest.fixture
def old_database(tmp_path: Path) -> Database:
    """A database exactly as Phase 1 created it."""
    connection = sqlite3.connect(tmp_path / "store.db")
    connection.executescript(VERSION_1)
    connection.close()
    return Database(tmp_path / "store.db")


@pytest.fixture
def service(tmp_path: Path, database: Database) -> DatasetService:
    result = DatasetService(database, DatasetFiles(tmp_path), Limits(), 10**9)
    result.prepare()
    return result


def state(database: Database) -> tuple[int, set[str], list[str]]:
    with database.connect() as connection:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        tables = {r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE sql > ''")}
        names = [r[0] for r in connection.execute("SELECT name FROM datasets")]
        names += [r[0] for r in connection.execute("SELECT name FROM analyses")]
    return version, tables, names


def stored(tmp_path: Path) -> list[Path]:
    return [*(tmp_path / "staging").iterdir(), *(tmp_path / "datasets").iterdir()]


def upload(service: DatasetService, *chunks: bytes | Exception) -> DatasetDetail:
    async def stream() -> AsyncIterator[bytes]:
        for chunk in chunks:
            if isinstance(chunk, Exception):
                raise chunk
            yield chunk

    return asyncio.run(service.upload("a.csv", stream(), ReadingChoices()))


def test_version_1_is_upgraded_without_losing_records(old_database: Database) -> None:
    old_database.initialise()
    old_database.initialise()
    tables = {"datasets", "analyses", "dataset_files"}
    assert state(old_database) == (SCHEMA_VERSION, tables, ["old.csv", "Old"])


def test_version_2_is_upgraded_without_losing_details(
    old_database: Database, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    with monkeypatch.context() as patch:
        patch.setattr(database_module, "_MIGRATIONS", database_module._MIGRATIONS[:2])
        patch.setattr(database_module, "SCHEMA_VERSION", 2)
        old_database.initialise()
        with old_database.connect() as connection:
            connection.execute(
                "INSERT INTO dataset_files VALUES "
                "('d1', 'csv', 9, 'abc', 'utf-16', 'semicolon', NULL, '[]')"
            )
    old_database.initialise()
    service = DatasetService(old_database, DatasetFiles(tmp_path), Limits(), 10**9)
    detail = service.detail("d1")
    assert (detail.name, detail.format, detail.size_bytes) == ("old.csv", "csv", 9)
    assert (detail.sha256, detail.encoding, detail.delimiter) == ("abc", "utf-16", "semicolon")
    assert (detail.sheet, detail.sheet_name) == (None, None)
    with old_database.connect() as connection:
        # Deleting a dataset still deletes its details.
        connection.execute("DELETE FROM datasets")
        assert connection.execute("SELECT COUNT(*) FROM dataset_files").fetchone()[0] == 0


def test_new_and_upgraded_databases_have_the_same_schema(
    old_database: Database, tmp_path: Path
) -> None:
    new = Database(tmp_path / "new.db")
    schemas = []
    for database in (old_database, new):
        database.initialise()
        with database.connect() as connection:
            rows = connection.execute("SELECT name, sql FROM sqlite_master ORDER BY name")
            schemas.append([tuple(row) for row in rows])
    assert schemas[0] == schemas[1]


def test_failed_upgrade_leaves_version_1_untouched(
    old_database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = state(old_database)
    broken = (*database_module._MIGRATIONS[:-1], "CREATE TABLE dataset_files (x); NOT SQL;")
    monkeypatch.setattr(database_module, "_MIGRATIONS", broken)
    with pytest.raises(StorageUnavailableError):
        old_database.initialise()
    assert state(old_database) == before
    monkeypatch.undo()
    old_database.initialise()
    assert state(old_database)[0] == SCHEMA_VERSION


def test_interrupted_upload_leaves_nothing(service: DatasetService, tmp_path: Path) -> None:
    with pytest.raises(UploadInterruptedError):
        upload(service, b"a,b\n1,", ClientDisconnect())
    with pytest.raises(RuntimeError):
        upload(service, b"a,b\n1,", RuntimeError())
    assert stored(tmp_path) == []


def test_cancelled_upload_leaves_nothing(service: DatasetService, tmp_path: Path) -> None:
    async def cancel_while_receiving() -> None:
        started = asyncio.Event()

        async def stream() -> AsyncIterator[bytes]:
            yield b"a\n1\n"
            started.set()
            await asyncio.sleep(60)

        task = asyncio.create_task(service.upload("a.csv", stream(), ReadingChoices()))
        await started.wait()
        assert len(stored(tmp_path)) == 1
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(cancel_while_receiving())
    assert stored(tmp_path) == []


def block_changes(database: Database, statement: str) -> None:
    with database.connect() as connection:
        connection.execute(
            f"CREATE TRIGGER block BEFORE {statement} BEGIN SELECT RAISE(ABORT, 'blocked'); END"
        )


def test_upload_that_cannot_be_recorded_leaves_nothing(
    service: DatasetService, database: Database, tmp_path: Path
) -> None:
    # The second of the two inserts fails, so the first must be undone as well.
    block_changes(database, "INSERT ON dataset_files")
    with pytest.raises(StorageUnavailableError):
        upload(service, b"a\n1\n")
    assert stored(tmp_path) == []
    assert service.list(0, 10).total == 0


def test_delete_that_fails_keeps_the_dataset(
    service: DatasetService, database: Database, tmp_path: Path
) -> None:
    dataset_id = upload(service, b"a\n1\n").id
    block_changes(database, "DELETE ON datasets")
    with pytest.raises(StorageUnavailableError):
        service.delete(dataset_id)
    assert stored(tmp_path) == [tmp_path / "datasets" / dataset_id]
    assert service.preview(dataset_id, 0, 10).rows[0].cells == ["1"]


def test_delete_removes_both_records(service: DatasetService, database: Database) -> None:
    service.delete(upload(service, b"a\n1\n").id)
    with database.connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM dataset_files").fetchone()[0] == 0


def test_disk_failure_is_reported_without_paths(
    service: DatasetService, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: object, **__: object) -> int:
        raise OSError(28, "No space left on device", str(tmp_path))

    monkeypatch.setattr(Path, "write_text", fail)
    with pytest.raises(StorageUnavailableError) as caught:
        upload(service, b"a\n1\n")
    assert str(tmp_path) not in caught.value.message
    assert stored(tmp_path) == []


def test_start_removes_unfinished_uploads_but_not_datasets(
    service: DatasetService, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    dataset_id = upload(service, b"a\n1\n").id
    leftover = tmp_path / "staging" / "crashed"
    leftover.mkdir()
    (leftover / "original").write_bytes(b"partial")
    unknown = tmp_path / "datasets" / "unknown"
    unknown.mkdir()
    with caplog.at_level(logging.WARNING, logger="bayescheck"):
        service.prepare()
    assert not leftover.exists()
    assert unknown.exists()
    assert "1 dataset folders have no record" in caplog.text
    assert service.preview(dataset_id, 0, 10).total_rows == 1


def test_file_that_cannot_be_removed_is_reported(
    service: DatasetService, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr("shutil.rmtree", lambda *_, **__: None)
    with (
        caplog.at_level(logging.WARNING, logger="bayescheck"),
        pytest.raises(UploadInterruptedError),
    ):
        upload(service, ClientDisconnect())
    assert "could not be removed" in caplog.text
