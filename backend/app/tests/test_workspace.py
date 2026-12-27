import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.exceptions import StorageUnavailableError
from app.services.workspace_service import RECENT_LIMIT, WorkspaceService
from app.storage.database import Database


def add_dataset(database: Database, key: int, status: str = "ready") -> None:
    with database.connect() as connection:
        connection.execute(
            "INSERT INTO datasets VALUES (?, ?, 10, 3, 2, ?, ?)",
            (f"d{key}", f"file-{key}.csv", status, f"2026-01-{key:02d}T00:00:00+00:00"),
        )


def add_analysis(database: Database, key: int, status: str) -> None:
    with database.connect() as connection:
        connection.execute(
            "INSERT INTO analyses VALUES (?, 'Example', 'welch_t', ?, ?)",
            (f"a{key}", status, f"2026-01-{key:02d}T00:00:00+00:00"),
        )


def test_new_workspace_is_empty(client: TestClient) -> None:
    assert client.get("/api/v1/workspace/summary").json() == {
        "current_dataset": None,
        "analyses": {"total": 0, "pending": 0, "completed": 0, "failed": 0},
        "available_checks": 0,
        "recent_datasets": [],
        "recent_analyses": [],
    }


def test_counts_cover_every_analysis_not_only_recent_ones(database: Database) -> None:
    for key in range(1, 8):
        add_analysis(database, key, "completed")
    add_analysis(database, 8, "pending")
    add_analysis(database, 9, "failed")

    summary = WorkspaceService(database).summary()

    assert summary.analyses.model_dump() == {
        "total": 9,
        "pending": 1,
        "completed": 7,
        "failed": 1,
    }
    assert [a.id for a in summary.recent_analyses] == ["a9", "a8", "a7", "a6", "a5"]


def test_current_dataset_skips_newer_failures(database: Database) -> None:
    add_dataset(database, 1)
    for key in range(2, 2 + RECENT_LIMIT):
        add_dataset(database, key, "failed")

    summary = WorkspaceService(database).summary()

    assert summary.current_dataset is not None
    assert summary.current_dataset.id == "d1"
    assert "d1" not in [d.id for d in summary.recent_datasets]


def add_valid_then_invalid_dataset(database: Database) -> None:
    insert = "INSERT INTO datasets VALUES (?, 'x', ?, 1, 0, 'ready', '2026-01-01T00:00:00Z')"
    with database.connect() as connection:
        connection.execute(insert, ("valid", 1))
        connection.execute(insert, ("invalid", -1))


def test_failed_write_is_rolled_back(database: Database) -> None:
    with pytest.raises(StorageUnavailableError):
        add_valid_then_invalid_dataset(database)
    assert WorkspaceService(database).summary().recent_datasets == []


def test_initialise_keeps_existing_data(database: Database) -> None:
    add_dataset(database, 1)
    database.initialise()
    assert len(WorkspaceService(database).summary().recent_datasets) == 1


def test_unknown_schema_version_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "future.db"
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA user_version = 99")
    connection.close()
    with pytest.raises(StorageUnavailableError, match="schema version 99"):
        Database(path).initialise()
