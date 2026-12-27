import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from app.core.logging import REQUEST_ID_HEADER


def test_unknown_route_uses_the_error_format(client: TestClient) -> None:
    response = client.get("/api/v1/nope")
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "not_found"
    assert error["request_id"] == response.headers[REQUEST_ID_HEADER]


def test_wrong_method_keeps_the_allow_header(client: TestClient) -> None:
    response = client.post("/api/v1/health")
    assert response.status_code == 405
    assert response.headers["allow"] == "GET"
    assert response.json()["error"]["code"] == "method_not_allowed"


def test_validation_error_names_the_field_but_not_the_value(app: FastAPI) -> None:
    @app.get("/api/v1/echo")
    def echo(count: int) -> int:
        return count

    with TestClient(app) as client:
        response = client.get("/api/v1/echo", params={"count": "private-value"})
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "query.count"
    assert "private-value" not in response.text


def test_unexpected_error_hides_internals_and_keeps_cors(app: FastAPI) -> None:
    @app.get("/api/v1/boom")
    def boom() -> None:
        raise RuntimeError("secret detail")

    with TestClient(app) as client:
        response = client.get("/api/v1/boom", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "secret detail" not in response.text
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert response.headers[REQUEST_ID_HEADER] == response.json()["error"]["request_id"]


def test_unknown_origin_gets_no_cors_permission(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"Origin": "https://example.com"})
    assert "access-control-allow-origin" not in response.headers


def test_valid_request_id_is_reused(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={REQUEST_ID_HEADER: "trace-42"})
    assert response.headers[REQUEST_ID_HEADER] == "trace-42"


@settings(suppress_health_check=[HealthCheck.function_scoped_fixture], deadline=None)
@given(st.text(st.characters(min_codepoint=32, max_codepoint=126), max_size=100))
def test_returned_request_id_is_always_safe(client: TestClient, supplied: str) -> None:
    response = client.get("/api/v1/health", headers={REQUEST_ID_HEADER: supplied})
    returned = response.headers[REQUEST_ID_HEADER]
    assert 1 <= len(returned) <= 64
    assert all(c.isascii() and (c.isalnum() or c in "_-") for c in returned)


def test_query_string_is_not_logged(client: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="bayescheck.requests"):
        client.get("/api/v1/health?patient=alice")
    ours = [r.getMessage() for r in caplog.records if r.name == "bayescheck.requests"]
    assert len(ours) == 1
    assert "/api/v1/health" in ours[0]
    assert "alice" not in ours[0]
