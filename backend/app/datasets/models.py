"""Types shared by dataset parsing and type inference."""

from dataclasses import dataclass
from typing import Literal

# Problems are reported by position. This caps how many positions are listed, never the count.
MAX_POSITIONS = 20

ColumnKind = Literal["numeric", "boolean", "datetime", "categorical", "text", "empty"]


@dataclass(frozen=True)
class Limits:
    max_bytes: int = 50_000_000
    max_cells: int = 5_000_000
    max_columns: int = 500
    # Workbooks are compressed, so a small file can hold a very large one.
    max_expanded_bytes: int = 200_000_000


@dataclass(frozen=True)
class Issue:
    """One reason a file was rejected. The message never contains cell values."""

    location: str
    message: str


class DatasetError(Exception):
    """The file cannot be loaded without guessing or losing data."""

    def __init__(self, code: str, issues: list[Issue], total: int | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.issues = tuple(issues[:MAX_POSITIONS])
        self.total = len(issues) if total is None else total


@dataclass(frozen=True)
class DatasetWarning:
    """Something the user should know about a file that was accepted.

    ``rows`` are data rows, where 1 is the first row after the header. ``lines`` are lines of the
    file, or rows as the spreadsheet numbers them. Both list at most ``MAX_POSITIONS`` entries;
    ``count`` is always complete.
    """

    code: str
    message: str
    count: int
    column: str | None = None
    rows: tuple[int, ...] = ()
    lines: tuple[int, ...] = ()


@dataclass(frozen=True)
class RawTable:
    """The cells of a file as text. Nothing is filled in.

    Text files have an encoding and a delimiter, and their cells are exactly the text in the file.
    Workbooks have a sheet, and their numbers and dates are written out as text.
    """

    names: tuple[str, ...]
    columns: tuple[tuple[str, ...], ...]
    warnings: tuple[DatasetWarning, ...]
    encoding: str | None = None
    delimiter: str | None = None
    # 1 is the first worksheet.
    sheet: int | None = None
    sheet_name: str | None = None

    @property
    def row_count(self) -> int:
        return len(self.columns[0])


@dataclass(frozen=True)
class ColumnType:
    """What a column appears to contain. Kept apart from the cells, which stay as text."""

    name: str
    kind: ColumnKind
    missing: int
    # How often each missing-value marker occurs, for example {"": 2, "NA": 1}.
    missing_markers: dict[str, int]
    distinct: int
    warnings: tuple[DatasetWarning, ...]


@dataclass(frozen=True)
class NumericProfile:
    """``None`` means undefined; ``ColumnProfile.unavailable`` says why."""

    mean: float | None
    std: float | None
    min: float
    q1: float
    median: float
    q3: float
    max: float
    skewness: float | None
    kurtosis: float | None
    zeros: int
    negatives: int


@dataclass(frozen=True)
class BooleanProfile:
    true_count: int
    true_percent: float
    false_count: int
    false_percent: float


@dataclass(frozen=True)
class DatetimeProfile:
    # The text from the file, so that no time zone or precision is lost.
    earliest: str
    latest: str
    range_seconds: float


@dataclass(frozen=True)
class CategoryCount:
    value: str
    count: int
    percent: float


@dataclass(frozen=True)
class CategoricalProfile:
    top: tuple[CategoryCount, ...]
    other_values: int
    other_count: int


@dataclass(frozen=True)
class TextProfile:
    shortest: int
    longest: int


@dataclass(frozen=True)
class ColumnProfile:
    """Percentages of missing values refer to all rows; other percentages to values present."""

    name: str
    kind: ColumnKind
    count: int
    missing: int
    missing_percent: float
    distinct: int
    unavailable: dict[str, str]
    numeric: NumericProfile | None = None
    boolean: BooleanProfile | None = None
    datetime: DatetimeProfile | None = None
    categorical: CategoricalProfile | None = None
    text: TextProfile | None = None
