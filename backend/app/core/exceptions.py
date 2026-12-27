"""Application errors and the single error format used by every endpoint."""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.schemas.error import ErrorBody, ErrorDetail, ErrorResponse


class AppError(Exception):
    """An expected failure whose message is safe to show to the user."""

    status_code = 400
    code = "bad_request"

    def __init__(self, message: str, details: list[ErrorDetail] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details


class StorageUnavailableError(AppError):
    status_code = 503
    code = "storage_unavailable"


class HostNotAllowedError(AppError):
    status_code = 403
    code = "host_not_allowed"


class InvalidFilenameError(AppError):
    code = "invalid_filename"


class UploadInterruptedError(AppError):
    code = "upload_interrupted"


class DatasetNotFoundError(AppError):
    status_code = 404
    code = "dataset_not_found"


class StorageFullError(AppError):
    status_code = 409
    code = "storage_full"


class UploadTooLargeError(AppError):
    status_code = 413
    code = "too_large"


class UnsupportedTypeError(AppError):
    status_code = 415
    code = "unsupported_type"


class DatasetRejectedError(AppError):
    """The file cannot be read. The code is the reason, so a client can offer a remedy."""

    status_code = 422

    def __init__(self, code: str, message: str, details: list[ErrorDetail]) -> None:
        super().__init__(message, details)
        self.code = code


def error_response(
    status_code: int,
    code: str,
    message: str,
    request_id: str | None,
    details: list[ErrorDetail] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorBody(code=code, message=message, details=details or [], request_id=request_id)
    )
    return JSONResponse(body.model_dump(), status_code=status_code, headers=headers)


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return error_response(
            exc.status_code, exc.code, exc.message, _request_id(request), exc.details
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Submitted values are not echoed back: they may be private data.
        details = [
            ErrorDetail(field=".".join(str(part) for part in item["loc"]), message=item["msg"])
            for item in exc.errors()
        ]
        return error_response(
            422,
            "validation_error",
            "Some values in the request are not valid.",
            _request_id(request),
            details,
        )

    @app.exception_handler(HTTPException)
    async def handle_http(request: Request, exc: HTTPException) -> JSONResponse:
        codes: dict[int, str] = {404: "not_found", 405: "method_not_allowed"}
        headers: Any = exc.headers
        return error_response(
            exc.status_code,
            codes.get(exc.status_code, "http_error"),
            str(exc.detail),
            _request_id(request),
            headers=dict(headers) if headers else None,
        )
