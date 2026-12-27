from typing import Annotated, Any
from urllib.parse import unquote
from uuid import UUID

from fastapi import APIRouter, Header, Query, Request

from app.api.dependencies import DatasetServiceDep
from app.core.exceptions import InvalidFilenameError, UnsupportedTypeError
from app.datasets.parsing import Encoding
from app.schemas.dataset import (
    DatasetDetail,
    DatasetList,
    DatasetPreview,
    DatasetProfile,
    DelimiterName,
)
from app.schemas.error import ErrorResponse
from app.services.dataset_service import ReadingChoices, check_choices, display_name

FILENAME_HEADER = "X-Filename"
UPLOAD_TYPE = "application/octet-stream"

Responses = dict[int | str, dict[str, Any]]


def _errors(**descriptions: str) -> Responses:
    return {
        int(status[1:]): {"model": ErrorResponse, "description": description}
        for status, description in descriptions.items()
    }


router = APIRouter(
    prefix="/datasets",
    tags=["datasets"],
    responses=_errors(
        _403="The API was addressed by an unknown host name",
        _503="Storage is unavailable",
    ),
)
NOT_FOUND = _errors(_404="The dataset does not exist")


@router.post(
    "/upload",
    status_code=201,
    summary="Upload, check and profile a CSV, TSV, TXT or XLSX file",
    description=(
        "Send the bytes of the file as the request body. They are stored unchanged. A file that "
        "would have to be repaired is rejected, and the error lists what is wrong and where."
    ),
    responses=_errors(
        _400="The file name is missing or not valid",
        _409="The storage limit has been reached",
        _413="The file is too large",
        _415="The file type or content type is not supported",
        _422="The file cannot be read without guessing or losing data",
    ),
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {UPLOAD_TYPE: {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def upload_dataset(
    request: Request,
    service: DatasetServiceDep,
    x_filename: Annotated[
        str, Header(description="Name of the file, percent-encoded as UTF-8. Used as a label only.")
    ],
    encoding: Annotated[Encoding | None, Query(description="Detected if left out")] = None,
    delimiter: Annotated[DelimiterName | None, Query(description="Detected if left out")] = None,
    sheet: Annotated[
        int | None,
        Query(
            ge=1,
            le=2**31,
            description="Worksheet of an XLSX workbook, where 1 is the first. Needed only if "
            "several are visible; the error then lists them.",
        ),
    ] = None,
) -> DatasetDetail:
    # Browsers let any website send a request without this type. With it, they ask this API for
    # permission first, and only the configured interface gets it.
    if request.headers.get("content-type") != UPLOAD_TYPE:
        raise UnsupportedTypeError(f"The content type must be {UPLOAD_TYPE}.")
    try:
        name = display_name(unquote(x_filename, errors="strict"))
    except UnicodeDecodeError:
        raise InvalidFilenameError("The file name is not valid UTF-8.") from None
    choices = ReadingChoices(encoding, delimiter, sheet)
    check_choices(name, choices)
    declared = request.headers.get("content-length", "")
    if declared.isdecimal() and int(declared) > service.max_upload_bytes:
        raise service.too_large()
    return await service.upload(name, request.stream(), choices)


@router.get("", summary="List datasets, newest first")
def list_datasets(
    service: DatasetServiceDep,
    offset: Annotated[int, Query(ge=0, le=2**31)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> DatasetList:
    return service.list(offset, limit)


@router.get("/{dataset_id}", summary="Describe a dataset and its warnings", responses=NOT_FOUND)
def get_dataset(dataset_id: UUID, service: DatasetServiceDep) -> DatasetDetail:
    return service.detail(dataset_id.hex)


@router.get(
    "/{dataset_id}/preview",
    summary="Read rows as text, without rounding or filling in values",
    responses=NOT_FOUND,
)
def preview_dataset(
    dataset_id: UUID,
    service: DatasetServiceDep,
    offset: Annotated[int, Query(ge=0, le=2**31)] = 0,
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
) -> DatasetPreview:
    return service.preview(dataset_id.hex, offset, limit)


@router.get(
    "/{dataset_id}/profile", summary="Read the statistics of each column", responses=NOT_FOUND
)
def profile_dataset(dataset_id: UUID, service: DatasetServiceDep) -> DatasetProfile:
    return service.profile(dataset_id.hex)


@router.delete(
    "/{dataset_id}", status_code=204, summary="Delete a dataset and its files", responses=NOT_FOUND
)
def delete_dataset(dataset_id: UUID, service: DatasetServiceDep) -> None:
    service.delete(dataset_id.hex)
