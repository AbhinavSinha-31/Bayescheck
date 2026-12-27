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
    file. Both list at most ``MAX_POSITIONS`` entries; ``count`` is always complete.
    """

    code: str
    message: str
    count: int
    column: str | None = None
    rows: tuple[int, ...] = ()
    lines: tuple[int, ...] = ()


@dataclass(frozen=True)
class RawTable:
    """The cells of a file as the text that was in it. Nothing is converted or filled in."""

    names: tuple[str, ...]
    columns: tuple[tuple[str, ...], ...]
    encoding: str
    delimiter: str
    warnings: tuple[DatasetWarning, ...]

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
