"""Stores uploaded datasets and answers questions about them."""

import hashlib
import json
import logging
import sys
import unicodedata
from collections.abc import AsyncIterator
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from typing import Any, get_args
from uuid import uuid4

from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect

from app.core.exceptions import (
    DatasetNotFoundError,
    DatasetRejectedError,
    InvalidFilenameError,
    StorageFullError,
    StorageUnavailableError,
    UnsupportedTypeError,
    UploadInterruptedError,
    UploadTooLargeError,
)
from app.datasets.excel import SheetRequiredError, parse_workbook
from app.datasets.inference import infer_types, is_missing
from app.datasets.models import DatasetError, Limits, RawTable
from app.datasets.parsing import Delimiter, Encoding, ParseOptions, parse_delimited
from app.datasets.profiling import profile_table
from app.schemas.dataset import (
    DatasetDetail,
    DatasetList,
    DatasetPreview,
    DatasetProfile,
    DelimiterName,
    PreviewColumn,
    PreviewRow,
    UploadLimits,
)
from app.schemas.error import ErrorDetail
from app.schemas.workspace import DatasetRecord
from app.storage.database import Database
from app.storage.dataset_files import ORIGINAL, PROFILE, DatasetFiles, storage_errors

WORKBOOK_EXTENSION = ".xlsx"
EXTENSIONS = (".csv", ".tsv", ".txt", WORKBOOK_EXTENSION)
MAX_NAME_LENGTH = 255
MAX_PREVIEW_CHARACTERS = 1_000

DELIMITERS: dict[DelimiterName, Delimiter] = {
    "comma": ",",
    "semicolon": ";",
    "tab": "\t",
    "pipe": "|",
}
_DELIMITER_NAMES: dict[str, DelimiterName] = {
    character: name for name, character in DELIMITERS.items()
}

# A stored dataset was accepted already. Lowering a limit later must not make it unreadable.
_NO_LIMITS = Limits(sys.maxsize, sys.maxsize, sys.maxsize, sys.maxsize)

_SELECT = "SELECT * FROM datasets JOIN dataset_files ON dataset_id = id "

logger = logging.getLogger("bayescheck.datasets")


def display_name(filename: str) -> str:
    """Check a file name from the browser. It is only a label and never becomes a path."""
    name = filename.replace("\\", "/").rsplit("/", 1)[-1].strip()
    if not name or len(name) > MAX_NAME_LENGTH:
        raise InvalidFilenameError(f"The file needs a name of 1 to {MAX_NAME_LENGTH} characters.")
    # Control and invisible formatting characters can disguise a name on screen.
    if any(unicodedata.category(character) in ("Cc", "Cf", "Cs") for character in name):
        raise InvalidFilenameError("The file name contains invisible characters. Rename the file.")
    if not name.lower().endswith(EXTENSIONS):
        raise UnsupportedTypeError("Only CSV, TSV, TXT and XLSX files can be uploaded.")
    return name


@dataclass(frozen=True)
class ReadingChoices:
    """What the user chose about reading a file. ``None`` means detect."""

    encoding: Encoding | None = None
    delimiter: DelimiterName | None = None
    sheet: int | None = None


def check_choices(name: str, choices: ReadingChoices) -> None:
    """Refuse choices that would have no effect, instead of ignoring them silently."""
    if name.lower().endswith(WORKBOOK_EXTENSION):
        given: dict[str, object] = {"encoding": choices.encoding, "delimiter": choices.delimiter}
        message = "This applies only to text files, not to a workbook."
    else:
        given = {"sheet": choices.sheet}
        message = "This applies only to XLSX workbooks."
    details = [ErrorDetail(field=field, message=message) for field, value in given.items() if value]
    if details:
        raise DatasetRejectedError(
            "unused_option", "A reading option does not apply to this file.", details
        )


class DatasetService:
    def __init__(
        self, database: Database, files: DatasetFiles, limits: Limits, max_storage_bytes: int
    ) -> None:
        self._database = database
        self._files = files
        self._limits = limits
        self._max_storage_bytes = max_storage_bytes
        # Reading a file needs a lot of memory, so uploads are processed one at a time.
        self._processing = Lock()
        # Guards the stored files and the table that was used last.
        self._reading = Lock()
        self._last_table: tuple[str, RawTable] | None = None

    def prepare(self) -> None:
        """Remove unfinished uploads. Files without a record are kept, but reported."""
        self._files.prepare()
        with self._database.connect() as connection:
            known = {row["id"] for row in connection.execute("SELECT id FROM datasets")}
        unknown = len(self._files.stored_ids() - known)
        if unknown:
            logger.warning("%d dataset folders have no record in the database", unknown)

    async def upload(
        self,
        name: str,
        chunks: AsyncIterator[bytes],
        choices: ReadingChoices,
    ) -> DatasetDetail:
        folder = self._files.stage()
        try:
            digest = await self._receive(folder / ORIGINAL, chunks)
            return await run_in_threadpool(self._process, folder, name, digest, choices)
        finally:
            # After success the folder has moved, and there is nothing to remove.
            self._files.discard(folder)

    async def _receive(self, path: Path, chunks: AsyncIterator[bytes]) -> str:
        digest = hashlib.sha256()
        size = 0
        with storage_errors(), path.open("xb") as file:
            try:
                async for chunk in chunks:
                    size += len(chunk)
                    if size > self._limits.max_bytes:
                        raise self.too_large()
                    digest.update(chunk)
                    file.write(chunk)
            except ClientDisconnect:
                raise UploadInterruptedError("The upload was interrupted.") from None
        return digest.hexdigest()

    @property
    def max_upload_bytes(self) -> int:
        return self._limits.max_bytes

    def too_large(self) -> UploadTooLargeError:
        return UploadTooLargeError(
            f"The file is larger than the limit of {self._limits.max_bytes:,} bytes."
        )

    def _process(
        self, folder: Path, name: str, digest: str, choices: ReadingChoices
    ) -> DatasetDetail:
        with self._processing:
            with storage_errors():
                data = (folder / ORIGINAL).read_bytes()
            if self._files.used_bytes() + len(data) > self._max_storage_bytes:
                raise StorageFullError(
                    "There is not enough room left for datasets. Delete one and try again."
                )
            with self._reading:
                # Free the memory of the last table before reading another.
                self._last_table = None
            is_workbook = name.lower().endswith(WORKBOOK_EXTENSION)
            try:
                table = _parse(data, choices, self._limits, is_workbook=is_workbook)
            except DatasetError as exc:
                raise _rejection(exc) from None
            types = infer_types(table)
            profile = DatasetProfile(
                rows=table.row_count, columns=list(profile_table(table, types))
            )
            with storage_errors():
                (folder / PROFILE).write_text(profile.model_dump_json(), encoding="utf-8")

            detail = DatasetDetail(
                id=uuid4().hex,
                name=name,
                rows=table.row_count,
                columns=len(table.names),
                missing_cells=sum(column.missing for column in types),
                status="ready",
                uploaded_at=datetime.now(UTC),
                format="xlsx" if is_workbook else "csv",
                size_bytes=len(data),
                sha256=digest,
                encoding=table.encoding,
                delimiter=_DELIMITER_NAMES[table.delimiter] if table.delimiter else None,
                sheet=table.sheet,
                sheet_name=table.sheet_name,
                warnings=[*table.warnings, *(w for column in types for w in column.warnings)],
            )
            with self._reading:
                self._files.publish(folder, detail.id)
                try:
                    self._insert(detail)
                except BaseException:
                    withdrawn = self._files.withdraw(detail.id)
                    if withdrawn:
                        self._files.discard(withdrawn)
                    raise
                self._last_table = (detail.id, table)
            return detail

    def _insert(self, detail: DatasetDetail) -> None:
        warnings = json.dumps([asdict(warning) for warning in detail.warnings])
        with self._database.connect() as connection:
            connection.execute(
                "INSERT INTO datasets "
                "(id, name, rows, columns, missing_cells, status, uploaded_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    detail.id,
                    detail.name,
                    detail.rows,
                    detail.columns,
                    detail.missing_cells,
                    detail.status,
                    detail.uploaded_at.isoformat(),
                ),
            )
            connection.execute(
                "INSERT INTO dataset_files "
                "(dataset_id, format, size_bytes, sha256, encoding, delimiter, sheet, "
                "sheet_name, warnings_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    detail.id,
                    detail.format,
                    detail.size_bytes,
                    detail.sha256,
                    detail.encoding,
                    detail.delimiter,
                    detail.sheet,
                    detail.sheet_name,
                    warnings,
                ),
            )

    def list(self, offset: int, limit: int) -> DatasetList:
        with self._database.connect() as connection:
            total = connection.execute("SELECT COUNT(*) FROM datasets").fetchone()[0]
            rows = connection.execute(
                "SELECT * FROM datasets ORDER BY uploaded_at DESC, id LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        return DatasetList(
            total=total,
            items=[DatasetRecord.model_validate(dict(row)) for row in rows],
            limits=UploadLimits(
                max_upload_bytes=self._limits.max_bytes,
                max_cells=self._limits.max_cells,
                max_columns=self._limits.max_columns,
                max_storage_bytes=self._max_storage_bytes,
            ),
        )

    def detail(self, dataset_id: str) -> DatasetDetail:
        with self._database.connect() as connection:
            row = connection.execute(_SELECT + "WHERE id = ?", (dataset_id,)).fetchone()
        if row is None:
            raise DatasetNotFoundError("This dataset does not exist. It may have been deleted.")
        values: dict[str, Any] = dict(row)
        values["warnings"] = json.loads(values.pop("warnings_json"))
        return DatasetDetail.model_validate(values)

    def profile(self, dataset_id: str) -> DatasetProfile:
        with self._reading:
            self.detail(dataset_id)
            return self._read_profile(dataset_id)

    def _read_profile(self, dataset_id: str) -> DatasetProfile:
        return DatasetProfile.model_validate_json(self._files.read(dataset_id, PROFILE))

    def preview(self, dataset_id: str, offset: int, limit: int) -> DatasetPreview:
        with self._reading:
            detail = self.detail(dataset_id)
            columns = self._read_profile(dataset_id).columns
            table = self._table(detail)
        end = min(offset + limit, table.row_count)
        return DatasetPreview(
            offset=offset,
            limit=limit,
            total_rows=table.row_count,
            columns=[PreviewColumn(name=c.name, kind=c.kind) for c in columns],
            rows=[_preview_row(table, index) for index in range(offset, end)],
        )

    def _table(self, detail: DatasetDetail) -> RawTable:
        if self._last_table and self._last_table[0] == detail.id:
            return self._last_table[1]
        self._last_table = None
        data = self._files.read(detail.id, ORIGINAL)
        if hashlib.sha256(data).hexdigest() != detail.sha256:
            raise StorageUnavailableError("The stored file has changed since it was uploaded.")
        # UTF-16 is recognised by its marker and cannot be chosen.
        encoding = next((e for e in get_args(Encoding) if e == detail.encoding), None)
        choices = ReadingChoices(encoding, detail.delimiter, detail.sheet)
        table = _parse(data, choices, _NO_LIMITS, is_workbook=detail.format == "xlsx")
        self._last_table = (detail.id, table)
        return table

    def delete(self, dataset_id: str) -> None:
        with self._reading:
            self.detail(dataset_id)
            if self._last_table and self._last_table[0] == dataset_id:
                self._last_table = None
            # Files go first, so that a crash cannot leave data the user believes is deleted.
            folder = self._files.withdraw(dataset_id)
            try:
                with self._database.connect() as connection:
                    connection.execute("DELETE FROM datasets WHERE id = ?", (dataset_id,))
            except BaseException:
                if folder:
                    self._files.publish(folder, dataset_id)
                raise
            if folder:
                self._files.discard(folder)


def _parse(data: bytes, choices: ReadingChoices, limits: Limits, *, is_workbook: bool) -> RawTable:
    if is_workbook:
        return parse_workbook(data, choices.sheet, limits)
    delimiter = DELIMITERS[choices.delimiter] if choices.delimiter else None
    return parse_delimited(data, ParseOptions(choices.encoding, delimiter), limits)


def _rejection(error: DatasetError) -> DatasetRejectedError:
    shown = len(error.issues)
    message = "This file could not be loaded."
    if isinstance(error, SheetRequiredError):
        message = "This workbook has several worksheets. Choose the one to load."
    if error.total > shown:
        message += f" {error.total:,} problems were found. The first {shown} are listed."
    details = [ErrorDetail(field=issue.location, message=issue.message) for issue in error.issues]
    return DatasetRejectedError(error.code, message, details)


def _preview_row(table: RawTable, index: int) -> PreviewRow:
    cells = [column[index] for column in table.columns]
    return PreviewRow(
        number=index + 1,
        cells=[cell[:MAX_PREVIEW_CHARACTERS] for cell in cells],
        missing=[i for i, cell in enumerate(cells) if is_missing(cell)],
        truncated=[i for i, cell in enumerate(cells) if len(cell) > MAX_PREVIEW_CHARACTERS],
    )
