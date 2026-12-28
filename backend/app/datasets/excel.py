"""Reads one worksheet of an XLSX workbook, or explains why it cannot.

openpyxl reads the structure of the workbook and its number formats. The cells are read here,
because openpyxl returns the same empty value for an empty cell and for a formula whose result was
never saved, and replaces dates it cannot represent. Nothing in a workbook is ever run.
"""

import csv
import io
import math
import re
import zipfile
import zlib
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime, time
from typing import IO, Any, Protocol, cast
from xml.etree.ElementTree import ParseError

import openpyxl
from defusedxml.ElementTree import XMLParser, fromstring
from openpyxl.reader.excel import ExcelReader
from openpyxl.styles.numbers import (
    BUILTIN_FORMATS,
    BUILTIN_FORMATS_MAX_SIZE,
    is_date_format,
    is_datetime,
    is_timedelta_format,
)
from openpyxl.styles.stylesheet import apply_stylesheet
from openpyxl.utils import get_column_letter, range_boundaries
from openpyxl.utils.datetime import WINDOWS_EPOCH, from_excel
from openpyxl.xml.constants import SHARED_STRINGS, SHEET_MAIN_NS

from app.datasets.models import MAX_POSITIONS, DatasetError, DatasetWarning, Issue, Limits, RawTable
from app.datasets.parsing import (
    check_column_count,
    column_names,
    file_error,
    share_strings,
)

if not openpyxl.DEFUSEDXML or openpyxl.LXML:
    raise RuntimeError("Workbooks can be read safely only with defusedxml and without lxml.")

# Parts that describe the workbook are read whole, so they are limited. Cells are streamed.
MAX_PART_BYTES = 20_000_000
MAX_ROWS = 1_048_576
MAX_COLUMNS = 16_384

_CHUNK = 1 << 16
_OLD_OR_ENCRYPTED = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
# expat joins the namespace and the name of an element like this.
_NS = SHEET_MAIN_NS + "}"
_NUMBER = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", re.ASCII)
# Up to 15 digits, a decimal number is already the shortest form of its 64-bit value.
_SHORT_NUMBER = re.compile(r"-?(?=[\d.]{1,16}$)(?:0|[1-9]\d*)(?:\.\d*[1-9])?", re.ASCII)
_ESCAPE = re.compile(r"_x([0-9A-Fa-f]{4})_")
_LITERALS = re.compile(r'"[^"]*"|\[[^\]]*\]|\\')
_PADDED = re.compile(r"0{2,}(?:[-/ .()]*0+)*", re.ASCII)

# What damaged workbooks make zipfile, expat, defusedxml and openpyxl raise.
_DAMAGE = (
    zipfile.BadZipFile,
    zlib.error,
    ParseError,
    ArithmeticError,
    AssertionError,
    AttributeError,
    EOFError,
    LookupError,
    NotImplementedError,
    OSError,
    RecursionError,
    TypeError,
    ValueError,
)


class SheetRequiredError(DatasetError):
    """The workbook has several worksheets, and none was chosen. Lists all of them."""

    def __init__(self, sheets: list["_Sheet"]) -> None:
        issues = [
            Issue(f"sheet {number}", sheet.name + ("" if sheet.visible else " (hidden)"))
            for number, sheet in enumerate(sheets, start=1)
        ]
        super().__init__("sheet_required", issues)
        self.issues = tuple(issues)


@dataclass(frozen=True)
class _Sheet:
    name: str
    path: str
    visible: bool


@dataclass(frozen=True)
class _Workbook:
    archive: zipfile.ZipFile
    sheets: list[_Sheet]
    # How each cell style shows numbers: see _style.
    styles: list[str]
    epoch: datetime
    strings_path: str | None
    recalculates: bool


def parse_workbook(data: bytes, sheet: int | None = None, limits: Limits | None = None) -> RawTable:
    """Read the worksheet with this number, where 1 is the first. ``None`` means the only one."""
    limits = limits or Limits()
    if len(data) > limits.max_bytes:
        raise file_error("too_large", f"The file is larger than {limits.max_bytes:,} bytes.")
    try:
        with _open_archive(data, limits) as archive:
            workbook = _read_structure(archive)
            number = _choose(workbook.sheets, sheet)
            return _read_sheet(workbook, number, limits, chosen=sheet is not None)
    except _DAMAGE:
        # The original error can contain cell values, so it is not passed on.
        raise _damaged() from None


def _damaged(location: str = "file", problem: str = "The workbook is damaged.") -> DatasetError:
    remedy = "Open it in a spreadsheet program, save it as .xlsx and upload it again."
    return DatasetError("malformed_workbook", [Issue(location, f"{problem} {remedy}")])


class _Archive(zipfile.ZipFile):
    """Refuses to load large parts into memory. openpyxl loads every part it needs with read()."""

    def read(self, name: str | zipfile.ZipInfo, pwd: bytes | None = None) -> bytes:
        info = name if isinstance(name, zipfile.ZipInfo) else self.getinfo(name)
        if info.file_size > MAX_PART_BYTES:
            raise file_error(
                "workbook_too_large",
                "The styles or structure of the workbook are too large to read. Copy the data "
                "to a new workbook.",
            )
        return super().read(name, pwd)


def _open_archive(data: bytes, limits: Limits) -> zipfile.ZipFile:
    if not data:
        raise file_error("empty_file", "The file is empty.")
    if data.startswith(_OLD_OR_ENCRYPTED):
        raise file_error(
            "unsupported_workbook",
            "The workbook is protected with a password or uses the old .xls format. Save it as "
            ".xlsx without a password.",
        )
    not_a_workbook = file_error(
        "not_a_workbook", "The file is not an Excel workbook, although its name ends in .xlsx."
    )
    if not data.startswith(b"PK"):
        raise not_a_workbook
    archive = _Archive(io.BytesIO(data))
    # zipfile never returns more than the size stated here, so a false statement cannot help.
    expanded = sum(info.file_size for info in archive.infolist())
    if expanded > limits.max_expanded_bytes:
        raise file_error(
            "workbook_too_large",
            f"The workbook expands to {expanded:,} bytes. The limit is "
            f"{limits.max_expanded_bytes:,}. Split it, or export the worksheet as CSV.",
        )
    if any(
        info.flag_bits & 1 or info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
        for info in archive.infolist()
    ):
        raise file_error("unsupported_workbook", "The workbook is encrypted or packed unusually.")
    names = {name.lower() for name in archive.namelist()}
    if "[content_types].xml" not in names:
        raise not_a_workbook
    if any(name.endswith("vbaproject.bin") for name in names):
        raise file_error(
            "unsupported_workbook", "The workbook contains macros. Save it as .xlsx without them."
        )
    if "xl/workbook.bin" in names:
        raise file_error(
            "unsupported_workbook", "The workbook is in the .xlsb format. Save it as .xlsx."
        )
    if "xl/workbook.xml" in names and b"purl.oclc.org/ooxml" in archive.read("xl/workbook.xml"):
        raise file_error(
            "unsupported_workbook",
            "The workbook uses the Strict Open XML format. Save it as an ordinary Excel workbook.",
        )
    return archive


def _read_structure(archive: zipfile.ZipFile) -> _Workbook:
    """Use the steps of openpyxl that are needed here. The others load images, themes and links."""
    # Any, because the published types leave out the attributes that hold the styles.
    reader: Any = ExcelReader(cast(IO[bytes], archive.fp), read_only=True, keep_links=False)
    reader.archive = archive
    reader.read_manifest()
    reader.read_workbook()
    apply_stylesheet(archive, reader.wb)

    sheets = [
        _Sheet(sheet.name, relation.target, sheet.state == "visible")
        for sheet, relation in reader.parser.find_sheets()
        if relation.Type.endswith("/worksheet")
    ]
    strings = reader.package.find(SHARED_STRINGS)
    # openpyxl reports that a recalculation is requested if the workbook does not mention it.
    root = fromstring(archive.read(reader.parser.workbook_part_name), forbid_dtd=True)
    calculation = root.find(f"{{{SHEET_MAIN_NS}}}calcPr")
    custom = reader.wb._number_formats
    return _Workbook(
        archive=archive,
        sheets=sheets,
        styles=[
            _style(
                _built_in_format(style.numFmtId)
                if style.numFmtId < BUILTIN_FORMATS_MAX_SIZE
                else custom[style.numFmtId - BUILTIN_FORMATS_MAX_SIZE]
            )
            for style in reader.wb._cell_styles
        ],
        epoch=reader.wb.epoch,
        strings_path=strings.PartName.lstrip("/") if strings else None,
        recalculates=calculation is not None and calculation.get("fullCalcOnLoad") in ("1", "true"),
    )


def _built_in_format(identifier: int) -> str:
    # Chinese, Japanese and Korean versions of Excel use these for dates and times. openpyxl does
    # not know them, and without this such dates would look like ordinary numbers.
    if 32 <= identifier <= 35:
        return "h:mm:ss"
    if 27 <= identifier <= 36 or 50 <= identifier <= 58:
        return "yyyy-mm-dd"
    return BUILTIN_FORMATS.get(identifier, "General")


def _style(number_format: str) -> str:
    """Say what a number with this format stands for. Empty if it is simply a number."""
    if is_timedelta_format(number_format):
        return "duration"
    if is_date_format(number_format):
        return "date" if is_datetime(number_format.lower()) == "date" else "datetime"
    shown = _LITERALS.sub("", number_format.split(";")[0])
    if "%" in shown:
        return "percentages"
    return "padded_numbers" if _PADDED.fullmatch(shown.strip()) else ""


def _choose(sheets: list[_Sheet], chosen: int | None) -> int:
    if not sheets:
        raise file_error("empty_file", "The workbook has no worksheets.")
    if chosen is not None:
        if chosen > len(sheets):
            count = "1 worksheet" if len(sheets) == 1 else f"{len(sheets)} worksheets"
            raise file_error("unknown_sheet", f"The workbook has only {count}.")
        return chosen
    visible = [number for number, sheet in enumerate(sheets, start=1) if sheet.visible]
    if len(visible) == 1:
        return visible[0]
    if len(sheets) == 1:
        return 1
    raise SheetRequiredError(sheets)


class _Target(Protocol):
    def start(self, tag: str, attributes: dict[str, str]) -> None: ...
    def data(self, text: str) -> None: ...
    def end(self, tag: str) -> None: ...


def _stream(file: IO[bytes], target: _Target) -> None:
    """Parse without building a tree, so that memory does not grow with the size of the XML."""
    parser = XMLParser(target=target, forbid_dtd=True)
    # Call the target directly. ElementTree would first copy every name and attribute, which takes
    # a third of the time. The handlers that defusedxml installed stay in place.
    expat = parser.parser
    expat.ordered_attributes = False
    expat.StartElementHandler = target.start
    expat.EndElementHandler = target.end
    expat.CharacterDataHandler = target.data
    while chunk := file.read(_CHUNK):
        parser.feed(chunk)
    parser.close()


def _decode(parts: list[str]) -> str:
    text = parts[0] if len(parts) == 1 else "".join(parts)
    if len(text) > csv.field_size_limit():
        raise file_error(
            "cell_too_long", f"A cell is longer than {csv.field_size_limit():,} characters."
        )
    # Workbooks write some characters as codes: a carriage return is _x000D_.
    return _ESCAPE.sub(_unescape, text) if "_x" in text else text


def _unescape(match: re.Match[str]) -> str:
    code = int(match[1], 16)
    # Half of a surrogate pair is not a character.
    return match[0] if 0xD800 <= code <= 0xDFFF else chr(code)


class _TextTarget:
    """Collects the text of strings. Pronunciation guides are not part of the text."""

    def __init__(self) -> None:
        self._parts: list[str] = []
        self._in_text = False
        self._in_guide = False

    def start(self, tag: str, attributes: dict[str, str]) -> None:
        if tag == _T:
            self._in_text = not self._in_guide
        elif tag == _GUIDE:
            self._in_guide = True

    def data(self, text: str) -> None:
        if self._in_text:
            self._parts.append(text)

    def end(self, tag: str) -> None:
        if tag == _T:
            self._in_text = False
        elif tag == _GUIDE:
            self._in_guide = False


class _StringsTarget(_TextTarget):
    def __init__(self) -> None:
        super().__init__()
        self.strings: list[str] = []

    def end(self, tag: str) -> None:
        super().end(tag)
        if tag == _STRING:
            self.strings.append(_decode(self._parts) if self._parts else "")
            self._parts = []


_T, _GUIDE, _STRING = f"{_NS}t", f"{_NS}rPh", f"{_NS}si"
_ROW, _CELL, _VALUE = f"{_NS}row", f"{_NS}c", f"{_NS}v"
_FORMULA, _MERGED = f"{_NS}f", f"{_NS}mergeCell"


@dataclass
class _Positions:
    """Counts occurrences and remembers where the first ones are."""

    count: int = 0
    first: tuple[int, ...] = ()

    def add(self, position: int) -> None:
        self.count += 1
        if len(self.first) < MAX_POSITIONS:
            self.first += (position,)

    def add_range(self, positions: range) -> None:
        self.count += len(positions)
        self.first += tuple(positions[: MAX_POSITIONS - len(self.first)])


class _SheetTarget(_TextTarget):
    """Assembles the table while the worksheet is parsed."""

    def __init__(self, workbook: _Workbook, strings: list[str], limits: Limits) -> None:
        super().__init__()
        self._strings = strings
        self._limits = limits
        self._convert = _converter(workbook)
        self._share = share_strings()
        self._letters: dict[str, int] = {}

        self._row = 0
        self._row_text = ""
        self._row_hidden = False
        self._cells: dict[int, str] = {}
        self._notes: list[tuple[str, int]] = []
        self._column = 0
        self._attributes: dict[str, str] = {}
        self._formula = False
        self._has_value = False

        self.header: dict[int, str] = {}
        self.header_row = 0
        self.last_row = 0
        self._last_column = 0
        self.columns: list[list[str]] = []
        self.rows = 0
        self.blank = _Positions()
        self.hidden = _Positions()
        # Data rows by kind of note and column.
        self.notes: dict[tuple[str, int], _Positions] = {}
        self.unsaved: list[str] = []
        self.unsaved_total = 0
        self.unnamed: list[Issue] = []
        self.unnamed_total = 0
        self.merged: list[str] = []

    def start(self, tag: str, attributes: dict[str, str]) -> None:
        if tag == _CELL:
            self._start_cell(attributes)
        elif tag == _VALUE:
            self._in_text = self._has_value = True
        elif tag == _FORMULA:
            self._formula = True
        elif tag == _ROW:
            self._start_row(attributes)
        elif tag == _MERGED:
            self.merged.append(attributes["ref"])
        else:
            super().start(tag, attributes)

    def end(self, tag: str) -> None:
        if tag == _VALUE:
            self._in_text = False
        elif tag == _CELL:
            self._end_cell()
        elif tag == _ROW:
            self._end_row()
        else:
            super().end(tag)

    def _start_row(self, attributes: dict[str, str]) -> None:
        row = int(attributes.get("r", self._row + 1))
        if not self._row < row <= MAX_ROWS:
            raise _damaged(f"row {row}", "The rows are not in order.")
        self._row = row
        self._row_text = str(row)
        self._row_hidden = attributes.get("hidden") in ("1", "true")
        self._column = 0

    def _start_cell(self, attributes: dict[str, str]) -> None:
        self._attributes = attributes
        self._formula = self._has_value = False
        self._parts = []
        reference = attributes.get("r")
        if reference is None:
            self._column += 1
            return
        letters = reference.removesuffix(self._row_text)
        column = self._letters.get(letters)
        if column is None or reference != letters + self._row_text:
            left, top, _, _ = range_boundaries(reference)
            if left is None or top != self._row:
                raise _damaged(f"row {self._row}", "A cell is in the wrong row.")
            column = self._letters[letters] = left
        if not self._column < column <= MAX_COLUMNS:
            raise _damaged(f"row {self._row}", "The cells are not in order.")
        self._column = column

    def _end_cell(self) -> None:
        kind = self._attributes.get("t", "n")
        if self._formula:
            # An empty result is saved as empty text. A number without digits was never saved.
            if not self._has_value or (not self._parts and kind != "str"):
                self.unsaved_total += 1
                if len(self.unsaved) < MAX_POSITIONS:
                    self.unsaved.append(self._location())
                return
            self._notes.append(("formula_results", self._column))
        if not self._parts:
            return
        text = _decode(self._parts)
        if kind == "s":
            index = int(text)
            if index < 0:
                raise IndexError
            text = self._strings[index]
        elif kind == "n":
            text, note = self._convert(text, self._attributes.get("s", "0"))
            if note:
                self._notes.append((note, self._column))
        elif kind == "b":
            text = {"0": "FALSE", "1": "TRUE", "false": "FALSE", "true": "TRUE"}[text.strip()]
        elif kind == "e":
            self._notes.append(("error_values", self._column))
        elif kind not in ("str", "inlineStr", "d"):
            raise ValueError
        if text:
            self._cells[self._column] = self._share(text)

    def _location(self) -> str:
        return f"cell {get_column_letter(self._column)}{self._row}"

    def _end_row(self) -> None:
        cells, notes = self._cells, self._notes
        self._cells, self._notes = {}, []
        if not cells:
            return
        # Rows without any text may be stored or left out. Both are blank.
        gap = range(self.last_row + 1, self._row)
        self.last_row = self._row
        if not self.header:
            self.blank.add_range(gap)
            self._read_header(cells)
            return
        if gap:
            self.blank.add_range(gap)
            if self.counts_blank_rows:
                self._reserve(len(gap))
                self.columns[0].extend([""] * len(gap))
                for column in self.columns[1:]:
                    column.extend([""] * len(gap))
        if max(cells) > self._last_column:
            self._report_unnamed(cells)
            return
        self._reserve(1)
        get = cells.get
        for position, column in enumerate(self.columns, start=1):
            column.append(get(position, ""))
        # A formula beside the table may have an empty result, which belongs to no column.
        for code, position in (note for note in notes if note[1] <= self._last_column):
            self.notes.setdefault((code, position), _Positions()).add(self.rows)
        if self._row_hidden:
            self.hidden.add(self._row)

    def _read_header(self, cells: dict[int, str]) -> None:
        self._last_column = max(cells)
        check_column_count(self._last_column, f"row {self._row}", self._limits)
        self.header, self.header_row = cells, self._row
        self.columns = [[] for _ in range(self._last_column)]

    @property
    def counts_blank_rows(self) -> bool:
        """With a single named column, a blank row is a row whose only value is missing."""
        return len(self.header) == 1

    def _reserve(self, rows: int) -> None:
        self.rows += rows
        if self.rows * self._last_column > self._limits.max_cells:
            raise file_error(
                "too_many_cells", f"The worksheet has more than {self._limits.max_cells:,} cells."
            )

    def _report_unnamed(self, cells: dict[int, str]) -> None:
        self.unnamed_total += 1
        if len(self.unnamed) < MAX_POSITIONS:
            column = get_column_letter(min(c for c in cells if c > self._last_column))
            self.unnamed.append(
                Issue(
                    f"cell {column}{self._row}",
                    f"This column has no name in row {self.header_row}, which is the first row "
                    "with content. Remove titles above the table and notes beside it.",
                )
            )


def _converter(workbook: _Workbook) -> Callable[[str, str], tuple[str, str]]:
    """Return a function that turns a stored number and its style into text and a note."""
    known: dict[str, str] = {}

    def convert(text: str, style: str) -> tuple[str, str]:
        meaning = known.get(style)
        if meaning is None:
            index = int(style)
            if index < 0:
                raise IndexError
            # A workbook without styles has none to look up.
            meaning = known[style] = workbook.styles[index] if workbook.styles else ""
        if not meaning and _SHORT_NUMBER.fullmatch(text):
            return text, ""
        number = _number_text(text)
        if meaning in ("date", "datetime"):
            return _date_text(float(number), meaning, workbook.epoch) or number, ""
        if meaning == "duration":
            return _duration_text(float(number)) or number, ""
        return number, meaning

    return convert


def _number_text(text: str) -> str:
    """Write a stored number in its shortest exact form.

    Spreadsheet programs store 0.29 as 0.28999999999999998, which is the same 64-bit number.
    """
    text = text.strip()
    if not _NUMBER.fullmatch(text):
        raise ValueError
    mantissa = re.split("[eE]", text)[0]
    if text.lstrip("+-").isdecimal() or len(re.sub(r"\D", "", mantissa).strip("0")) > 17:
        return text
    number = float(text)
    if number == 0 or math.isinf(number):
        return text
    shortest = repr(number)
    return shortest if "." in mantissa else shortest.removesuffix(".0")


def _date_text(serial: float, meaning: str, epoch: datetime) -> str | None:
    """Return None for numbers that do not stand for a date, which are then kept as numbers."""
    # Excel counts 29 February 1900 as day 60, but that day never existed.
    if serial < 0 or (epoch == WINDOWS_EPOCH and 60 <= serial < 61):
        return None
    try:
        moment = from_excel(serial, epoch)
    except OverflowError:
        return None
    if isinstance(moment, time):
        return moment.isoformat() if meaning == "datetime" else None
    if not isinstance(moment, datetime):
        return None
    if meaning == "date" and moment.time() == time():
        return moment.date().isoformat()
    return moment.isoformat(sep=" ")


def _duration_text(days: float) -> str | None:
    if not abs(days) < 1e9:
        return None
    total = round(abs(days) * 86_400_000)
    minutes, milliseconds = divmod(total, 60_000)
    hours, minutes = divmod(minutes, 60)
    seconds = f"{milliseconds // 1000:02}" + (
        f".{milliseconds % 1000:03}" if milliseconds % 1000 else ""
    )
    return f"{'-' if days < 0 and total else ''}{hours}:{minutes:02}:{seconds}"


_NOTES = {
    "formula_results": "Some values are results of formulas. They were read as they were last "
    "saved, and not calculated again.",
    "error_values": "Some cells contain a spreadsheet error such as #N/A or #DIV/0!. They are kept "
    "as text. Correct them, or leave the cells empty if the values are missing.",
    "percentages": "The spreadsheet shows these numbers as percentages. The stored numbers are "
    "used, so 50% is 0.5.",
    "padded_numbers": "The spreadsheet shows these numbers with leading zeros, which are not part "
    "of the stored numbers. If they are IDs, format the column as text and enter them again.",
}


def _read_sheet(workbook: _Workbook, number: int, limits: Limits, *, chosen: bool) -> RawTable:
    sheet = workbook.sheets[number - 1]
    strings = _StringsTarget()
    if workbook.strings_path and workbook.strings_path in workbook.archive.namelist():
        with workbook.archive.open(workbook.strings_path) as file:
            _stream(file, strings)
    target = _SheetTarget(workbook, strings.strings, limits)
    with workbook.archive.open(sheet.path) as file:
        _stream(file, target)

    if target.unsaved_total:
        message = (
            "This formula has no saved result. Open the workbook in a spreadsheet program, save "
            "it and upload it again."
        )
        issues = [Issue(location, message) for location in target.unsaved]
        raise DatasetError("formulas_without_results", issues, target.unsaved_total)
    if target.unnamed_total:
        raise DatasetError("unnamed_values", target.unnamed, target.unnamed_total)
    if not target.header:
        raise file_error("empty_file", "The worksheet is empty.")
    if not target.rows:
        raise file_error("no_rows", "The worksheet has column names but no rows of data.")

    # Empty columns to the left of the table are not part of it.
    first = min(target.header)
    first = next((p for p in range(1, first) if any(target.columns[p - 1])), first)
    header = [target.header.get(p, "") for p in range(first, len(target.columns) + 1)]
    names, warnings = column_names(
        header, f"row {target.header_row}", lambda position: get_column_letter(first + position - 1)
    )
    warnings += _sheet_warnings(workbook, target, chosen=chosen)
    for (code, position), rows in sorted(target.notes.items(), key=lambda item: item[0][1]):
        if position >= first:
            name = names[position - first]
            warnings.append(DatasetWarning(code, _NOTES[code], rows.count, name, rows=rows.first))
    return RawTable(
        names=names,
        columns=tuple(tuple(column) for column in target.columns[first - 1 :]),
        warnings=tuple(warnings),
        sheet=number,
        sheet_name=sheet.name,
    )


def _sheet_warnings(
    workbook: _Workbook, target: _SheetTarget, *, chosen: bool
) -> Iterable[DatasetWarning]:
    others = len(workbook.sheets) - 1
    if others and not chosen:
        message = "The workbook also has hidden worksheets, which were not read."
        yield DatasetWarning("hidden_sheets", message, others)
    if workbook.recalculates and any(code == "formula_results" for code, _ in target.notes):
        message = (
            "The workbook asks for its formulas to be calculated when it is opened, so the saved "
            "results may be wrong. Open it in a spreadsheet program, save it and upload it again."
        )
        yield DatasetWarning("outdated_results", message, 1)
    merged = _Positions()
    # Workbooks list merged cells in any order.
    tops = [range_boundaries(reference)[1] for reference in target.merged]
    for top in sorted(top for top in tops if top is not None and top <= target.last_row):
        merged.add(top)
    for code, message, rows in (
        (
            "merged_cells",
            "Merged cells keep a value only in their first cell. The others count as missing.",
            merged,
        ),
        (
            "hidden_rows",
            "Rows that are hidden in the spreadsheet, for example by a filter, are included.",
            target.hidden,
        ),
        (
            "blank_rows_as_missing" if target.counts_blank_rows else "blank_rows_skipped",
            "Blank rows were counted as rows with a missing value."
            if target.counts_blank_rows
            else "Blank rows were skipped.",
            target.blank,
        ),
    ):
        if rows.count:
            yield DatasetWarning(code, message, rows.count, lines=rows.first)
