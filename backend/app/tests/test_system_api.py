from importlib.metadata import version
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import __version__
from app.core.modules import MODULES, module_statuses


def test_health_reports_ok(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": __version__}


def test_health_fails_when_storage_is_broken(client: TestClient, tmp_path: Path) -> None:
    (tmp_path / "bayescheck.db").write_bytes(b"this is not a database" * 100)
    response = client.get("/api/v1/health")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "storage_unavailable"


def test_system_info_reports_installed_versions(client: TestClient) -> None:
    body = client.get("/api/v1/system/info").json()
    assert body["packages"]["scipy"] == version("scipy")
    assert set(body["packages"]) == {"numpy", "pandas", "scipy", "statsmodels", "scikit-learn"}


def test_only_datasets_are_advertised(client: TestClient) -> None:
    modules = client.get("/api/v1/system/info").json()["modules"]
    assert [m["id"] for m in modules] == [m.id for m in MODULES]
    assert [m["id"] for m in modules if m["available"]] == ["datasets"]


def test_module_becomes_available_when_its_route_is_served(app: FastAPI) -> None:
    @app.post("/api/v1/analysis/descriptive")
    def describe() -> None: ...

    available = {m.id for m in module_statuses(app) if m.available}
    assert available == {"datasets", "analysis"}


def test_openapi_document_is_served(client: TestClient) -> None:
    paths = client.get("/api/openapi.json").json()["paths"]
    assert "/api/v1/health" in paths
    assert "/api/v1/workspace/summary" in paths
