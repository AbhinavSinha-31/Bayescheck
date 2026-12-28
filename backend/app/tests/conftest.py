from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.storage.database import Database


@pytest.fixture
def app(tmp_path: Path) -> FastAPI:
    return create_app(
        Settings(
            _env_file=None, environment="test", data_dir=tmp_path, allowed_hosts=["testserver"]
        )
    )


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def database(tmp_path: Path) -> Database:
    store = Database(tmp_path / "store.db")
    store.initialise()
    return store
