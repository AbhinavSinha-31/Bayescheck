import hashlib
import logging
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from urllib.parse import quote
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services import dataset_service
from app.tests.workbooks import raw, table, text_row

URL = "/api/v1/datasets"
CSV = b"id,score,when\r\n007, 1.50,2026-01-02\r\n008,NA,2026-01-03\r\n010,4,\r\n"
UPLOAD_HEADERS = {"Content-Type": "application/octet-stream"}


def upload(client: TestClient, data: bytes = CSV, name: str = "trial.csv", **params: str) -> Any:
    headers = {**UPLOAD_HEADERS, "X-Filename": quote(name)}
    return client.post(f"{URL}/upload", content=data, headers=headers, params=params)


def files_in(data_dir: Path) -> list[str]:
    folders = (data_dir / "staging", data_dir / "datasets")
    return [str(p.relative_to(data_dir)) for folder in folders for p in folder.rglob("*")]


def client_with(tmp_path: Path, **settings: Any) -> TestClient:
    values: dict[str, Any] = {
        "environment": "test",
        "data_dir": tmp_path,
        "allowed_hosts": ["testserver"],
    }
    return TestClient(create_app(Settings(_env_file=None, **(values | settings))))


def assert_nothing_stored(client: TestClient, tmp_path: Path) -> None:
    assert files_in(tmp_path) == []
    assert client.get(URL).json()["total"] == 0


def test_upload_describes_the_dataset(client: TestClient) -> None:
    response = upload(client)
    assert response.status_code == 201
    body = response.json()
    assert {key: body[key] for key in ("name", "format", "rows", "columns", "missing_cells")} == {
        "name": "trial.csv",
        "format": "csv",
        "rows": 3,
        "columns": 3,
        "missing_cells": 2,
    }
    assert (body["status"], body["encoding"], body["delimiter"]) == ("ready", "utf-8", "comma")
    assert (body["size_bytes"], body["sha256"]) == (len(CSV), hashlib.sha256(CSV).hexdigest())
    (warning,) = body["warnings"]
    assert (warning["code"], warning["column"], warning["rows"]) == (
        "leading_zeros",
        "id",
        [1, 2, 3],
    )
    assert client.get(f"{URL}/{body['id']}").json() == body


def test_workbook_is_uploaded_previewed_profiled_and_deleted(tmp_path: Path) -> None:
    data = table(["ignored"], [1], Trial=[["id", "score"], ["007", 0.29], ["008", None]])
    with client_with(tmp_path) as client:
        body = upload(client, data, "Trial.XLSX", sheet="2").json()
        assert (body["format"], body["sheet"], body["sheet_name"]) == ("xlsx", 2, "Trial")
        assert (body["encoding"], body["delimiter"]) == (None, None)
        assert (body["rows"], body["columns"], body["missing_cells"]) == (2, 2, 1)
        path = f"{URL}/{body['id']}"
        assert client.get(path).json() == body
        preview = client.get(f"{path}/preview").json()
        assert [row["cells"] for row in preview["rows"]] == [["007", "0.29"], ["008", ""]]
        assert client.get(f"{path}/profile").json()["columns"][1]["numeric"]["mean"] == 0.29
        assert (tmp_path / "datasets" / body["id"] / "original").read_bytes() == data
    # The same worksheet is read again after a restart, even if the limits are lower now.
    lower = {"max_upload_bytes": 1, "max_cells": 1, "max_columns": 1, "max_expanded_bytes": 1}
    with client_with(tmp_path, **lower) as client:
        assert client.get(f"{path}/preview").json() == preview
        assert client.delete(path).status_code == 204
        assert client.get(path).status_code == 404
        assert_nothing_stored(client, tmp_path)


def test_worksheet_must_be_chosen(client: TestClient, tmp_path: Path) -> None:
    data = table(["a"], [1], Second=[["b"], [2]])
    response = upload(client, data, "a.xlsx")
    error = response.json()["error"]
    assert (response.status_code, error["code"]) == (422, "sheet_required")
    assert error["message"] == "This workbook has several worksheets. Choose the one to load."
    assert error["details"] == [
        {"field": "sheet 1", "message": "Sheet"},
        {"field": "sheet 2", "message": "Second"},
    ]
    assert upload(client, data, "a.xlsx", sheet="3").json()["error"]["code"] == "unknown_sheet"
    for sheet in ("0", "-1", "x", str(2**70)):
        error = upload(client, data, "a.xlsx", sheet=sheet).json()["error"]
        assert error["code"] == "validation_error"
    assert_nothing_stored(client, tmp_path)


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (CSV, "not_a_workbook"),
        (b"PK\x03\x04", "malformed_workbook"),
        (table(["a", "b"], [1, "=A2"]), "formulas_without_results"),
        (table(["private title"], ["a", "b"]), "unnamed_values"),
        (raw(text_row(1, "a") + '<row r="2"><c><v>private</v></c></row>'), "malformed_workbook"),
    ],
)
def test_bad_workbook_is_explained_and_leaves_nothing_behind(
    client: TestClient, tmp_path: Path, data: bytes, code: str
) -> None:
    response = upload(client, data, "a.xlsx")
    assert (response.status_code, response.json()["error"]["code"]) == (422, code)
    assert "private" not in response.text
    assert_nothing_stored(client, tmp_path)


@pytest.mark.parametrize(
    ("name", "choice", "value"),
    [
        ("a.csv", "sheet", "1"),
        ("a.xlsx", "encoding", "utf-8"),
        ("a.xlsx", "delimiter", "comma"),
    ],
)
def test_choices_that_do_not_apply_are_refused(
    client: TestClient, tmp_path: Path, name: str, choice: str, value: str
) -> None:
    response = upload(client, CSV, name, **{choice: value})
    error = response.json()["error"]
    assert (response.status_code, error["code"]) == (422, "unused_option")
    assert [detail["field"] for detail in error["details"]] == [choice]
    assert_nothing_stored(client, tmp_path)


def test_expanded_size_limit(tmp_path: Path) -> None:
    with client_with(tmp_path, max_expanded_bytes=1000) as client:
        error = upload(client, table(["a"], [1]), "a.xlsx").json()["error"]
        assert error["code"] == "workbook_too_large"
        assert upload(client).status_code == 201


def test_original_bytes_are_kept(client: TestClient, tmp_path: Path) -> None:
    data = '\ufeffname;note\r\nπ;"a\r\nb"\r\n\r\n'.encode()
    dataset_id = upload(client, data).json()["id"]
    assert (tmp_path / "datasets" / dataset_id / "original").read_bytes() == data
    assert list((tmp_path / "staging").iterdir()) == []


def test_preview_shows_the_text_of_the_file(client: TestClient) -> None:
    dataset_id = upload(client).json()["id"]
    body = client.get(f"{URL}/{dataset_id}/preview").json()
    assert (body["offset"], body["limit"], body["total_rows"]) == (0, 50, 3)
    assert body["columns"] == [
        {"name": "id", "kind": "text"},
        {"name": "score", "kind": "numeric"},
        {"name": "when", "kind": "datetime"},
    ]
    assert body["rows"] == [
        {"number": 1, "cells": ["007", " 1.50", "2026-01-02"], "missing": [], "truncated": []},
        {"number": 2, "cells": ["008", "NA", "2026-01-03"], "missing": [1], "truncated": []},
        {"number": 3, "cells": ["010", "4", ""], "missing": [2], "truncated": []},
    ]


def test_preview_pages(client: TestClient) -> None:
    data = b"n\n" + b"".join(b"%d\n" % i for i in range(1, 1001))
    dataset_id = upload(client, data).json()["id"]

    def numbers(**params: int) -> list[int]:
        rows = client.get(f"{URL}/{dataset_id}/preview", params=params).json()["rows"]
        assert [row["cells"] for row in rows] == [[str(row["number"])] for row in rows]
        return [row["number"] for row in rows]

    assert numbers() == list(range(1, 51))
    assert numbers(limit=500) == list(range(1, 501))
    assert numbers(offset=990, limit=25) == list(range(991, 1001))
    assert numbers(offset=1000) == []


@pytest.mark.parametrize(
    "params", [{"limit": 0}, {"limit": 501}, {"offset": -1}, {"offset": 2**70}]
)
def test_preview_range_is_checked(client: TestClient, params: dict[str, int]) -> None:
    response = client.get(f"{URL}/{uuid4()}/preview", params=params)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_long_cells_are_cut_in_the_preview_and_marked(client: TestClient) -> None:
    dataset_id = upload(client, b"a,b\n" + b"x" * 5_000 + b",1\n").json()["id"]
    (row,) = client.get(f"{URL}/{dataset_id}/preview").json()["rows"]
    assert (len(row["cells"][0]), row["truncated"]) == (1_000, [0])


def test_profile(client: TestClient) -> None:
    dataset_id = upload(client).json()["id"]
    body = client.get(f"{URL}/{dataset_id}/profile").json()
    assert body["rows"] == 3
    identifier, score, when = body["columns"]
    assert (identifier["kind"], identifier["numeric"]) == ("text", None)
    assert identifier["text"] == {"shortest": 3, "longest": 3}
    assert (score["count"], score["missing"], score["numeric"]["mean"]) == (2, 1, 2.75)
    assert score["numeric"]["skewness"] is None
    assert score["unavailable"]["skewness"] == "At least 3 values are needed."
    assert when["datetime"] == {
        "earliest": "2026-01-02",
        "latest": "2026-01-03",
        "range_seconds": 86400,
    }


def test_list_is_newest_first_and_includes_the_limits(client: TestClient) -> None:
    ids = [upload(client, name=f"{i}.csv").json()["id"] for i in range(3)]
    body = client.get(URL, params={"limit": 2}).json()
    assert body["total"] == 3
    assert [item["id"] for item in body["items"]] == [ids[2], ids[1]]
    assert [i["id"] for i in client.get(URL, params={"offset": 2}).json()["items"]] == [ids[0]]
    assert body["limits"] == {
        "max_upload_bytes": 50_000_000,
        "max_cells": 5_000_000,
        "max_columns": 500,
        "max_storage_bytes": 1_000_000_000,
    }


def test_overview_reports_the_upload(client: TestClient) -> None:
    dataset_id = upload(client).json()["id"]
    summary = client.get("/api/v1/workspace/summary").json()
    assert summary["current_dataset"]["id"] == dataset_id
    assert summary["current_dataset"]["missing_cells"] == 2


def test_delete_removes_the_record_and_the_files(client: TestClient, tmp_path: Path) -> None:
    kept = upload(client, name="kept.csv").json()["id"]
    dataset_id = upload(client).json()["id"]
    response = client.delete(f"{URL}/{dataset_id}")
    assert (response.status_code, response.content) == (204, b"")
    for path in ("", "/preview", "/profile"):
        assert client.get(f"{URL}/{dataset_id}{path}").status_code == 404
    assert client.delete(f"{URL}/{dataset_id}").status_code == 404
    assert client.get(f"{URL}/{kept}/preview").status_code == 200
    assert [p.name for p in (tmp_path / "datasets").iterdir()] == [kept]
    assert list((tmp_path / "staging").iterdir()) == []


@pytest.mark.parametrize("path", ["", "/preview", "/profile"])
def test_unknown_dataset(client: TestClient, path: str) -> None:
    response = client.get(f"{URL}/{uuid4()}{path}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "dataset_not_found"


@pytest.mark.parametrize(
    "identifier", ["..%2F..%2Fbayescheck.db", "original", "%00", "a" * 32 + "z"]
)
def test_identifiers_cannot_be_paths(client: TestClient, identifier: str) -> None:
    for method in ("GET", "DELETE"):
        assert client.request(method, f"{URL}/{identifier}").status_code in (404, 422)


@pytest.mark.parametrize(
    ("data", "code", "field"),
    [
        (b"", "empty_file", "file"),
        (b"a,b\n", "no_rows", "file"),
        (b"a,a\n1,2\n", "duplicate_columns", "line 1"),
        (b"a,b\n1,2\nprivate\n", "inconsistent_rows", "line 3"),
        (b'a,b\n"1,2\n', "malformed_quotes", "line 2"),
        (b"a,b\ncaf\xe9,2\n", "invalid_encoding", "line 2"),
        (b"a;b,c\n1;2,3\n", "ambiguous_delimiter", "file"),
        (b"PK\x03\x04\x00\x00", "not_text", "file"),
    ],
)
def test_bad_file_is_explained_and_leaves_nothing_behind(
    client: TestClient, tmp_path: Path, data: bytes, code: str, field: str
) -> None:
    response = upload(client, data)
    assert response.status_code == 422
    error = response.json()["error"]
    assert (error["code"], error["details"][0]["field"]) == (code, field)
    assert "private" not in response.text
    assert_nothing_stored(client, tmp_path)


def test_error_says_when_not_every_problem_is_listed(client: TestClient) -> None:
    error = upload(client, b"a,b\n" + b"1\n" * 1234).json()["error"]
    assert "1,234 problems were found. The first 20 are listed." in error["message"]
    assert len(error["details"]) == 20


def test_choices_resolve_what_cannot_be_detected(client: TestClient) -> None:
    data = "a;b,c\ncafé;2,3\n".encode("windows-1252")
    response = upload(client, data, encoding="windows-1252", delimiter="semicolon")
    assert response.status_code == 201
    dataset_id = response.json()["id"]
    (row,) = client.get(f"{URL}/{dataset_id}/preview").json()["rows"]
    assert row["cells"] == ["café", "2,3"]


@pytest.mark.parametrize("params", [{"encoding": "utf-7"}, {"delimiter": ","}])
def test_unknown_choices_are_refused(
    client: TestClient, tmp_path: Path, params: dict[str, str]
) -> None:
    assert upload(client, CSV, "a.csv", **params).status_code == 422
    assert_nothing_stored(client, tmp_path)


@pytest.mark.parametrize(
    ("name", "label"),
    [
        ("../../etc/passwd.csv", "passwd.csv"),
        ("C:\\fakepath\\trial.csv", "trial.csv"),
        ("CON.csv", "CON.csv"),
        ("<b>données π.CSV", "<b>données π.CSV"),
    ],
)
def test_file_name_is_only_a_label(
    client: TestClient, tmp_path: Path, name: str, label: str
) -> None:
    body = upload(client, name=name).json()
    assert body["name"] == label
    prefix = Path("datasets") / body["id"]
    expected = {str(prefix), str(prefix / "original"), str(prefix / "profile.json")}
    assert set(files_in(tmp_path)) == expected


@pytest.mark.parametrize(
    ("name", "status", "code"),
    [
        ("", 400, "invalid_filename"),
        ("folder/", 400, "invalid_filename"),
        ("x" * 252 + ".csv", 400, "invalid_filename"),
        ("a\nb.csv", 400, "invalid_filename"),
        ("vsc.\u202etxt.csv", 400, "invalid_filename"),
        ("trial.xls", 415, "unsupported_type"),
        ("trial.xlsm", 415, "unsupported_type"),
        ("trial.xlsb", 415, "unsupported_type"),
        ("trial", 415, "unsupported_type"),
    ],
)
def test_unsuitable_file_names(
    client: TestClient, tmp_path: Path, name: str, status: int, code: str
) -> None:
    response = upload(client, name=name)
    assert (response.status_code, response.json()["error"]["code"]) == (status, code)
    assert_nothing_stored(client, tmp_path)


def test_file_name_header_is_required_and_must_be_utf8(client: TestClient) -> None:
    assert client.post(f"{URL}/upload", content=CSV, headers=UPLOAD_HEADERS).status_code == 422
    headers = {**UPLOAD_HEADERS, "X-Filename": "%ff.csv"}
    response = client.post(f"{URL}/upload", content=CSV, headers=headers)
    assert (response.status_code, response.json()["error"]["code"]) == (400, "invalid_filename")


@pytest.mark.parametrize(
    "content_type", [None, "text/plain", "multipart/form-data; boundary=x", "text/csv"]
)
def test_requests_a_website_can_send_without_permission_are_refused(
    client: TestClient, tmp_path: Path, content_type: str | None
) -> None:
    headers = {"X-Filename": "a.csv"} | ({"Content-Type": content_type} if content_type else {})
    response = client.post(f"{URL}/upload", content=CSV, headers=headers)
    assert (response.status_code, response.json()["error"]["code"]) == (415, "unsupported_type")
    assert_nothing_stored(client, tmp_path)


@pytest.mark.parametrize(
    ("origin", "allowed"), [("http://localhost:5173", 200), ("https://x.test", 400)]
)
def test_only_the_interface_may_upload_from_a_browser(
    client: TestClient, origin: str, allowed: int
) -> None:
    headers = {
        "Origin": origin,
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type,x-filename",
    }
    response = client.options(f"{URL}/upload", headers=headers)
    assert response.status_code == allowed
    assert ("access-control-allow-origin" in response.headers) == (allowed == 200)


def test_unknown_host_names_cannot_reach_private_data(client: TestClient) -> None:
    dataset_id = upload(client).json()["id"]
    headers = {"Host": "rebound.example"}
    for path in (URL, f"{URL}/{dataset_id}/preview", "/api/v1/workspace/summary"):
        response = client.get(path, headers=headers)
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "host_not_allowed"
    assert client.delete(f"{URL}/{dataset_id}", headers=headers).status_code == 403
    assert client.get("/api/v1/health", headers=headers).status_code == 200


@pytest.mark.parametrize("host", ["localhost:8000", "127.0.0.1:8000", "[::1]:8000", "LOCALHOST"])
def test_local_host_names_are_allowed_by_default(tmp_path: Path, host: str) -> None:
    app = create_app(Settings(_env_file=None, environment="test", data_dir=tmp_path))
    with TestClient(app) as client:
        assert client.get(URL, headers={"Host": host}).status_code == 200


@pytest.mark.parametrize("chunked", [False, True], ids=["declared", "chunked"])
def test_size_limit(tmp_path: Path, chunked: bool) -> None:
    def body(size: int) -> bytes | Iterator[bytes]:
        data = b"a\n" + b"1\n" * ((size - 2) // 2)
        return (data[i : i + 10] for i in range(0, size, 10)) if chunked else data

    headers = {**UPLOAD_HEADERS, "X-Filename": "a.csv"}
    with client_with(tmp_path, max_upload_bytes=100) as client:
        response = client.post(f"{URL}/upload", content=body(102), headers=headers)
        assert (response.status_code, response.json()["error"]["code"]) == (413, "too_large")
        assert_nothing_stored(client, tmp_path)
        response = client.post(f"{URL}/upload", content=body(100), headers=headers)
        assert response.status_code == 201


@pytest.mark.parametrize(
    ("setting", "code"), [("max_cells", "too_many_cells"), ("max_columns", "too_many_columns")]
)
def test_other_limits(tmp_path: Path, setting: str, code: str) -> None:
    with client_with(tmp_path, **{setting: 2}) as client:
        response = upload(client)
        assert (response.status_code, response.json()["error"]["code"]) == (422, code)
        assert_nothing_stored(client, tmp_path)


def test_storage_limit(tmp_path: Path) -> None:
    with client_with(tmp_path, max_storage_bytes=len(CSV) + 100) as client:
        first = upload(client).json()["id"]
        before = files_in(tmp_path)
        response = upload(client)
        assert (response.status_code, response.json()["error"]["code"]) == (409, "storage_full")
        assert files_in(tmp_path) == before
        client.delete(f"{URL}/{first}")
        assert upload(client).status_code == 201


@pytest.mark.parametrize("codec", ["utf-8", "utf-8-sig", "utf-16"])
def test_datasets_survive_a_restart_and_lower_limits(tmp_path: Path, codec: str) -> None:
    data = "naïve,b\nπ,2\n".encode(codec)
    with client_with(tmp_path) as client:
        dataset_id = upload(client, data).json()["id"]
        before = client.get(f"{URL}/{dataset_id}/preview").json()
    with client_with(tmp_path, max_upload_bytes=1, max_cells=1, max_columns=1) as client:
        assert client.get(f"{URL}/{dataset_id}/preview").json() == before


def test_reading_alternates_between_datasets(client: TestClient) -> None:
    ids = [upload(client, b"a\n%d\n" % i).json()["id"] for i in range(3)]
    for i in (0, 2, 1, 0):
        (row,) = client.get(f"{URL}/{ids[i]}/preview").json()["rows"]
        assert row["cells"] == [str(i)]


def test_changed_workbook_is_not_shown_as_the_original(tmp_path: Path) -> None:
    with client_with(tmp_path) as client:
        dataset_id = upload(client, table(["a"], [1]), "a.xlsx").json()["id"]
    (tmp_path / "datasets" / dataset_id / "original").write_bytes(table(["a"], [2]))
    with client_with(tmp_path) as client:
        assert client.get(f"{URL}/{dataset_id}/preview").status_code == 503


def test_changed_file_is_not_shown_as_the_original(tmp_path: Path) -> None:
    with client_with(tmp_path) as client:
        dataset_id = upload(client).json()["id"]
    (tmp_path / "datasets" / dataset_id / "original").write_bytes(b"id,score,when\n1,2,3\n")
    with client_with(tmp_path) as client:
        response = client.get(f"{URL}/{dataset_id}/preview")
    assert response.status_code == 503
    assert "has changed" in response.json()["error"]["message"]


def test_dataset_with_lost_files_can_still_be_deleted(client: TestClient, tmp_path: Path) -> None:
    dataset_id = upload(client).json()["id"]
    (tmp_path / "datasets" / dataset_id).rename(tmp_path / "elsewhere")
    response = client.get(f"{URL}/{dataset_id}/profile")
    assert response.status_code == 503
    assert str(tmp_path) not in response.text
    assert client.delete(f"{URL}/{dataset_id}").status_code == 204


def test_unexpected_failure_leaves_nothing_behind(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: object) -> None:
        raise MemoryError

    monkeypatch.setattr(dataset_service, "profile_table", fail)
    response = upload(client)
    assert (response.status_code, response.json()["error"]["code"]) == (500, "internal_error")
    assert_nothing_stored(client, tmp_path)


def test_simultaneous_uploads_are_all_stored(client: TestClient) -> None:
    with ThreadPoolExecutor(4) as pool:
        responses = list(pool.map(lambda i: upload(client, b"a\n%d\n" % i), range(8)))
    assert [r.status_code for r in responses] == [201] * 8
    for i, response in enumerate(responses):
        (row,) = client.get(f"{URL}/{response.json()['id']}/preview").json()["rows"]
        assert row["cells"] == [str(i)]


def test_file_names_and_values_are_not_logged(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG, logger="bayescheck"):
        upload(client, b"a,b\nalice\n", name="patients.csv")
        upload(client, b"a\nalice\n", name="patients.csv")
    ours = [r.getMessage() for r in caplog.records if r.name.startswith("bayescheck")]
    assert len(ours) == 2
    assert "patients" not in "".join(ours)
    assert "alice" not in "".join(ours)


def test_production_has_no_dataset_routes(tmp_path: Path) -> None:
    with client_with(tmp_path, environment="production") as client:
        assert upload(client).status_code == 404
        assert upload(client, table(["a"], [1]), "a.xlsx").status_code == 404
        assert client.get(URL).status_code == 404
        assert client.delete(f"{URL}/{uuid4()}").status_code == 404
        assert not [p for p in client.get("/api/openapi.json").json()["paths"] if "datasets" in p]
        modules = client.get("/api/v1/system/info").json()["modules"]
        assert not any(module["available"] for module in modules)
        # Phase 1 keeps working under any host name, as it does on a hosting service.
        headers = {"Host": "service.example"}
        assert client.get("/api/v1/workspace/summary", headers=headers).status_code == 200
    assert not (tmp_path / "datasets").exists()


@pytest.mark.parametrize(
    ("environment", "enable", "status"),
    [("production", True, 200), ("development", False, 404), ("development", None, 200)],
)
def test_dataset_routes_can_be_switched(
    tmp_path: Path, environment: str, enable: bool | None, status: int
) -> None:
    with client_with(tmp_path, environment=environment, enable_datasets=enable) as client:
        assert client.get(URL).status_code == status


def test_settings_come_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BAYESCHECK_ENVIRONMENT", "production")
    monkeypatch.setenv("BAYESCHECK_MAX_UPLOAD_BYTES", "1000")
    monkeypatch.setenv("BAYESCHECK_ALLOWED_HOSTS", '["data.example"]')
    settings = Settings(_env_file=None)
    assert not settings.datasets_enabled
    assert (settings.max_upload_bytes, settings.allowed_hosts) == (1000, ["data.example"])
    monkeypatch.setenv("BAYESCHECK_ENABLE_DATASETS", "true")
    assert Settings(_env_file=None).datasets_enabled
    monkeypatch.setenv("BAYESCHECK_MAX_CELLS", "0")
    with pytest.raises(ValueError, match="greater than 0"):
        Settings(_env_file=None)
