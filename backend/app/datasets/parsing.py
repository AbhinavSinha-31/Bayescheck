"""Reads delimited text into a table of unmodified strings, or explains why it cannot.

Pandas is not used here because it repairs damaged files silently: it renames duplicate columns,
pads short rows, and turns the first column into an index when every row is too long.
"""

import csv
import io
import unicodedata
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from itertools import islice
from typing import Literal

from app.datasets.models import (
    MAX_POSITIONS,
    DatasetError,
    DatasetWarning,
    Issue,
    Limits,
    RawTable,
)

Encoding = Literal["utf-8", "windows-1252", "latin-1"]
Delimiter = Literal[",", ";", "\t", "|"]

DELIMITERS: tuple[Delimiter, ...] = (",", ";", "\t", "|")
DELIMITER_NAMES = {",": "comma", ";": "semicolon", "\t": "tab", "|": "vertical bar"}
_SAMPLE_RECORDS = 50
_MAX_SHARED_VALUES = 100_000

# UTF-32 comes first: its little-endian marker starts with the UTF-16 one.
_BYTE_ORDER_MARKS = (
    (b"\xff\xfe\x00\x00", "utf-32"),
    (b"\x00\x00\xfe\xff", "utf-32"),
    (b"\xef\xbb\xbf", "utf-8"),
    (b"\xff\xfe", "utf-16"),
    (b"\xfe\xff", "utf-16"),
)


@dataclass(frozen=True)
class ParseOptions:
    """Choices the user made. ``None`` means detect, and refuse if the answer is unclear."""

    encoding: Encoding | None = None
    delimiter: Delimiter | None = None


@dataclass(frozen=True)
class _Source:
    """The bytes of a file that has been checked, and how to decode them."""

    data: bytes
    encoding: str
    codec: str


def parse_delimited(
    data: bytes, options: ParseOptions | None = None, limits: Limits | None = None
) -> RawTable:
    options = options or ParseOptions()
    limits = limits or Limits()
    if len(data) > limits.max_bytes:
        raise file_error("too_large", f"The file is larger than {limits.max_bytes:,} bytes.")
    source = _check_text(data, options.encoding)
    delimiter = options.delimiter or _detect_delimiter(source)
    return _read(source, delimiter, limits)


def file_error(code: str, message: str, location: str = "file") -> DatasetError:
    return DatasetError(code, [Issue(location, message)])


def _check_text(data: bytes, chosen: Encoding | None) -> _Source:
    """Decode the whole file once to be sure that it is text. The result is not kept."""
    marked = next((name for mark, name in _BYTE_ORDER_MARKS if data.startswith(mark)), None)
    if marked == "utf-32":
        raise file_error("unsupported_encoding", "UTF-32 is not supported. Save the file as UTF-8.")
    if marked and chosen and chosen != marked:
        raise file_error(
            "encoding_conflict",
            f"The file is marked as {marked.upper()}, which differs from the chosen encoding.",
        )
    if marked != "utf-16" and b"\x00" in data:
        raise file_error(
            "not_text",
            "The file contains NUL bytes, so it is not plain text. "
            "If it is a spreadsheet, export it as CSV in UTF-8.",
        )
    encoding = marked or chosen or "utf-8"
    codec = "utf-8-sig" if marked == "utf-8" else encoding
    try:
        text = data.decode(codec)
    except UnicodeDecodeError as exc:
        if encoding == "utf-16":
            raise file_error("invalid_encoding", "The file is not valid UTF-16.") from None
        line = len(data[: exc.start].splitlines()) or 1
        raise file_error(
            "invalid_encoding",
            f"The text is not valid {encoding.upper()}. "
            "Choose the encoding the file was saved with, or save it as UTF-8.",
            f"line {line}",
        ) from None
    if "\x00" in text:
        raise file_error("not_text", "The file contains NUL characters, so it is not plain text.")
    if not text or text.isspace():
        raise file_error("empty_file", "The file is empty.")
    return _Source(data, encoding, codec)


def _records(source: _Source, delimiter: str) -> Iterator[tuple[int, list[str]]]:
    """Yield each record with the line it starts on. Quoted cells may span several lines."""
    # Decoding line by line avoids StringIO, which holds four bytes for every character.
    # newline="" keeps line breaks inside quoted cells exactly as they are in the file.
    lines = io.TextIOWrapper(io.BytesIO(source.data), encoding=source.codec, newline="")
    reader = csv.reader(lines, delimiter=delimiter, strict=True)
    while True:
        line = reader.line_num + 1
        try:
            record = next(reader)
        except StopIteration:
            return
        except csv.Error as exc:
            if "field limit" in str(exc):
                message = (
                    f"A cell is longer than {csv.field_size_limit():,} characters. "
                    "A quotation mark may be missing."
                )
                raise file_error("cell_too_long", message, f"line {line}") from None
            message = "A quotation mark is missing or misplaced in the row that starts here."
            raise file_error("malformed_quotes", message, f"line {line}") from None
        yield line, record


def _is_blank_line(record: list[str]) -> bool:
    return not record or (len(record) == 1 and not record[0].strip())


def _detect_delimiter(source: _Source) -> Delimiter:
    """Find the only delimiter that splits the first records into equal rows."""
    consistent: list[Delimiter] = []
    # If the file is damaged, use the likeliest delimiter so that the error describes the damage.
    likeliest: Delimiter = ","
    best_score = 0
    for delimiter in DELIMITERS:
        widths: list[int] = []
        complete = True
        try:
            for _, record in islice(_records(source, delimiter), _SAMPLE_RECORDS):
                if not _is_blank_line(record):
                    widths.append(len(record))
        except DatasetError:
            complete = False
        if not widths or widths[0] == 1:
            continue
        matching = widths.count(widths[0])
        if complete and matching == len(widths):
            consistent.append(delimiter)
        if matching > best_score:
            likeliest, best_score = delimiter, matching
    if len(consistent) > 1:
        names = " or ".join(DELIMITER_NAMES[d] for d in consistent)
        raise file_error(
            "ambiguous_delimiter",
            f"The columns could be separated by {names}. Choose which one is correct.",
        )
    return consistent[0] if consistent else likeliest


def _read(source: _Source, delimiter: str, limits: Limits) -> RawTable:
    records = _records(source, delimiter)
    blank_lines: list[int] = []
    header: list[str] = []
    header_line = 0
    for line, record in records:
        if _is_blank_line(record) and record != [""]:
            blank_lines.append(line)
            continue
        header_line, header = line, record
        break
    if not header:
        raise file_error("empty_file", "The file is empty.")
    location = f"line {header_line}"
    check_column_count(len(header), location, limits)
    names, warnings = column_names(header, location)

    width = len(names)
    columns: list[list[str]] = [[] for _ in names]
    appenders = [column.append for column in columns]
    bad_rows: list[Issue] = []
    bad_total = 0
    rows = 0
    blank_cells: list[int] = []
    share = share_strings()
    for line, record in records:
        if len(record) != width:
            if width > 1 and _is_blank_line(record):
                blank_lines.append(line)
                continue
            if record:
                bad_total += 1
                if bad_total <= MAX_POSITIONS:
                    found = f"Expected {_values(width)} but found {len(record)}."
                    bad_rows.append(Issue(f"line {line}", found))
                continue
            # With a single column, an empty line is a row whose only value is missing.
            blank_cells.append(line)
            record = [""]
        rows += 1
        if rows * width > limits.max_cells:
            raise file_error(
                "too_many_cells", f"The file has more than {limits.max_cells:,} cells."
            )
        for append, value in zip(appenders, record, strict=True):
            append(share(value))

    if bad_total:
        raise DatasetError("inconsistent_rows", bad_rows, bad_total)
    if not rows:
        raise file_error("no_rows", "The file has column names but no rows of data.")
    if blank_lines:
        message = "Blank lines were skipped."
        warnings.append(_line_warning("blank_lines_skipped", message, blank_lines))
    if blank_cells:
        message = "Blank lines were counted as rows with a missing value."
        warnings.append(_line_warning("blank_lines_as_missing", message, blank_cells))
    return RawTable(
        names=names,
        columns=tuple(tuple(column) for column in columns),
        encoding=source.encoding,
        delimiter=delimiter,
        warnings=tuple(warnings),
    )


def share_strings() -> Callable[[str], str]:
    """Return a function that gives equal cells one shared string, to save memory."""
    shared: dict[str, str] = {}

    def share(value: str) -> str:
        # The limit bounds the cost when most values are different.
        if len(shared) < _MAX_SHARED_VALUES:
            return shared.setdefault(value, value)
        return shared.get(value, value)

    return share


def _values(count: int) -> str:
    return "1 value" if count == 1 else f"{count} values"


def _line_warning(code: str, message: str, lines: list[int]) -> DatasetWarning:
    return DatasetWarning(code, message, len(lines), lines=tuple(lines[:MAX_POSITIONS]))


def check_column_count(count: int, location: str, limits: Limits) -> None:
    if count > limits.max_columns:
        raise file_error(
            "too_many_columns",
            f"The file has {count:,} columns. The limit is {limits.max_columns:,}.",
            location,
        )


def column_names(
    header: list[str], location: str, label_of: Callable[[int], str] = str
) -> tuple[tuple[str, ...], list[DatasetWarning]]:
    """Check the names. ``label_of`` turns a position, starting at 1, into what the user sees."""
    # Names that look the same on screen count as duplicates.
    positions: dict[str, list[int]] = {}
    for position, name in enumerate(header, start=1):
        visible = unicodedata.normalize("NFC", name).strip()
        if visible:
            positions.setdefault(visible, []).append(position)
    duplicates = [
        Issue(
            location,
            f"Columns {', '.join(map(label_of, where))} have the same name. "
            "Give each its own name.",
        )
        for where in positions.values()
        if len(where) > 1
    ]
    if duplicates:
        raise DatasetError("duplicate_columns", duplicates)

    names: list[str] = []
    warnings: list[DatasetWarning] = []
    for position, name in enumerate(header, start=1):
        if name.strip():
            names.append(name)
            if name != name.strip():
                message = "This column name starts or ends with a space. It was kept as it is."
                warnings.append(DatasetWarning("spaces_in_name", message, 1, column=name))
            continue
        label = f"Unnamed column {position}"
        while label in positions:
            label += " (blank)"
        names.append(label)
        message = (
            f"Column {label_of(position)} has no name in the file, so it is shown as “{label}”."
        )
        warnings.append(DatasetWarning("unnamed_column", message, 1, column=label))
    return tuple(names), warnings
