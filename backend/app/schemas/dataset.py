from typing import Literal

from pydantic import BaseModel

from app.datasets.models import ColumnKind, ColumnProfile, DatasetWarning
from app.schemas.workspace import DatasetRecord

DelimiterName = Literal["comma", "semicolon", "tab", "pipe"]


class DatasetDetail(DatasetRecord):
    format: Literal["csv", "xlsx"]
    size_bytes: int
    sha256: str
    # Text files only.
    encoding: str | None
    delimiter: DelimiterName | None
    # Workbooks only. 1 is the first worksheet.
    sheet: int | None = None
    sheet_name: str | None = None
    warnings: list[DatasetWarning]


class UploadLimits(BaseModel):
    max_upload_bytes: int
    max_cells: int
    max_columns: int
    max_storage_bytes: int


class DatasetList(BaseModel):
    total: int
    items: list[DatasetRecord]
    limits: UploadLimits


class DatasetProfile(BaseModel):
    rows: int
    columns: list[ColumnProfile]


class PreviewColumn(BaseModel):
    name: str
    kind: ColumnKind


class PreviewRow(BaseModel):
    # 1 is the first row after the header.
    number: int
    # The text from the file, including markers such as "NA". Numbers and dates of a workbook are
    # written out as text.
    cells: list[str]
    # Positions in ``cells``, starting at 0, that count as missing.
    missing: list[int]
    # Positions in ``cells`` that are cut short because they are very long.
    truncated: list[int]


class DatasetPreview(BaseModel):
    offset: int
    limit: int
    total_rows: int
    columns: list[PreviewColumn]
    rows: list[PreviewRow]
