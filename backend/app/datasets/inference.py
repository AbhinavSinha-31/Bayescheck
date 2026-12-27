"""Works out what each column contains, without changing any cell.

A type is assigned only if every value fits it exactly. Otherwise the column stays text and a
warning says why.
"""

import math
import re
from collections import Counter
from collections.abc import Callable, Sequence
from datetime import datetime
from decimal import Decimal

from app.datasets.models import (
    MAX_POSITIONS,
    ColumnKind,
    ColumnType,
    DatasetWarning,
    RawTable,
)

# Compared after removing outer spaces. Case matters, and "None" is deliberately not included.
MISSING_MARKERS = frozenset({"", "NA", "N/A", "n/a", "NaN", "nan", "NULL", "null"})

# Every integer up to this size has an exact 64-bit floating-point value.
MAX_EXACT_INTEGER = 2**53

# Text with few, repeated values is treated as categories.
MAX_CATEGORIES = 50

_NUMBER = re.compile(r"[+-]?(?P<int>\d*)(?:\.(?P<frac>\d*))?(?:[eE][+-]?\d+)?", re.ASCII)
# Most numbers in real files. They need none of the slower checks in number_problem.
_ORDINARY_NUMBER = re.compile(r"-?(?:0|[1-9]\d{0,14})(?:\.\d{1,300})?", re.ASCII)
_DATE = re.compile(
    r"\d{4}-\d{2}-\d{2}"
    r"(?:[T ](?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d{1,6})?)?"
    r"(?P<zone>Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)?)?",
    re.ASCII,
)
_OTHER_DATE = re.compile(
    r"\d{1,2}([/-])\d{1,2}\1(?:\d{4}|\d{2})|\d{1,2}\.\d{1,2}\.\d{4}|\d{4}/\d{1,2}/\d{1,2}",
    re.ASCII,
)


def is_missing(value: str) -> bool:
    return value.strip() in MISSING_MARKERS


def number_problem(value: str) -> str | None:
    """Return None if the value is a number that can be used exactly as written.

    Otherwise return why not: ``not_a_number``, ``leading_zeros``, ``large_integers`` or
    ``out_of_range``.
    """
    value = value.strip()
    if _ORDINARY_NUMBER.fullmatch(value):
        return None
    match = _NUMBER.fullmatch(value)
    if match is None or not (match["int"] or match["frac"]):
        return "not_a_number"
    whole = match["int"]
    if len(whole) > 1 and whole[0] == "0":
        return "leading_zeros"
    number = float(value)
    # Compared as digits, because converting to a float is what loses the difference.
    digits = whole if "e" not in value.lower() else ""
    if len(digits) > 16 or int(digits or 0) > MAX_EXACT_INTEGER:
        return "large_integers"
    mantissa = whole + (match["frac"] or "")
    if math.isinf(number) or (number == 0 and mantissa.strip("0")):
        return "out_of_range"
    return None


def loses_digits(value: str) -> bool:
    """True if a number has more digits than calculations can keep (about 15 to 17)."""
    value = value.strip()
    if len(value) <= 15:
        return False
    kept = repr(float(value))
    return kept != value and Decimal(kept) != Decimal(value)


def parse_datetime(value: str) -> datetime | None:
    """Read an ISO 8601 date or date and time. Any other order of day and month is ambiguous."""
    value = value.strip()
    if not _DATE.fullmatch(value):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def infer_types(table: RawTable) -> tuple[ColumnType, ...]:
    return tuple(
        infer_column(name, cells) for name, cells in zip(table.names, table.columns, strict=True)
    )


def infer_column(name: str, cells: Sequence[str]) -> ColumnType:
    # Each distinct value is examined once, however often it occurs.
    counts = Counter(cells)
    markers: Counter[str] = Counter()
    values: list[str] = []
    for value, occurrences in counts.items():
        if is_missing(value):
            markers[value.strip()] += occurrences
        else:
            values.append(value)
    missing = markers.total()

    def warn(code: str, message: str, applies: Callable[[str], bool]) -> DatasetWarning:
        affected = {value for value in counts if applies(value)}
        rows = [row for row, value in enumerate(cells, start=1) if value in affected]
        return DatasetWarning(code, message, len(rows), name, rows=tuple(rows[:MAX_POSITIONS]))

    kind, warnings = _classify(values, len(cells) - missing, warn)
    if kind in ("categorical", "text") and any(markers):
        # "NA" can also be a real value, such as the country code of Namibia.
        warnings.append(
            warn(
                "missing_markers",
                "NA, NULL and similar text is counted as missing. Check that it is not a real "
                "value in this column.",
                lambda value: is_missing(value) and bool(value.strip()),
            )
        )
    return ColumnType(name, kind, missing, dict(markers), len(values), tuple(warnings))


def _classify(
    values: list[str],
    present: int,
    warn: Callable[[str, str, Callable[[str], bool]], DatasetWarning],
) -> tuple[ColumnKind, list[DatasetWarning]]:
    """Choose a type from the distinct values that are not missing."""
    if not values:
        return "empty", []

    problems = {value: number_problem(value) for value in values}
    exact = [value for value, problem in problems.items() if problem is None]
    if len(exact) == len(values):
        if any(loses_digits(value) for value in values):
            message = "Some numbers have more digits than calculations can keep."
            return "numeric", [
                warn("reduced_precision", message, lambda v: v in problems and loses_digits(v))
            ]
        return "numeric", []
    if all(value.strip().lower() in ("true", "false") for value in values):
        return "boolean", []

    dates = {value: parse_datetime(value) for value in values}
    parsed = [date for date in dates.values() if date is not None]
    if len(parsed) == len(values):
        if len({date.tzinfo is None for date in parsed}) == 1:
            return "datetime", []
        message = "Only some dates have a time zone, so this column is kept as text."
        warning = warn("mixed_time_zones", message, _has_no_zone)
        return _text_kind(values, present), [warning]

    warnings = _reasons_for_text(values, problems, dates, warn)
    return _text_kind(values, present), warnings


def _has_no_zone(value: str) -> bool:
    date = parse_datetime(value)
    return date is not None and date.tzinfo is None


def _reasons_for_text(
    values: list[str],
    problems: dict[str, str | None],
    dates: dict[str, datetime | None],
    warn: Callable[[str, str, Callable[[str], bool]], DatasetWarning],
) -> list[DatasetWarning]:
    """Explain why a column that resembles numbers or dates is kept as text."""
    kept = {
        "leading_zeros": "Some values start with 0, like an ID, so this column is kept as text.",
        "large_integers": "Some whole numbers are too large to calculate with exactly, so this "
        "column is kept as text.",
        "out_of_range": "Some numbers are too large or too small to calculate with, so this "
        "column is kept as text.",
    }
    numeric_looking = sum(problem != "not_a_number" for problem in problems.values())
    if numeric_looking == len(values):
        found = set(problems.values())
        return [
            warn(code, message, lambda value, code=code: problems.get(value) == code)  # type: ignore[misc]
            for code, message in kept.items()
            if code in found
        ]
    if 2 * numeric_looking >= len(values):
        message = "Some values are not numbers, so this column is kept as text."
        return [warn("mixed_values", message, lambda v: problems.get(v) == "not_a_number")]

    if all(_OTHER_DATE.fullmatch(value.strip()) for value in values):
        message = (
            "These look like dates, but the order of day and month is not certain. They are kept "
            "as text. Use the form 2026-12-31 to have them read as dates."
        )
        return [warn("ambiguous_dates", message, lambda value: value in dates)]
    if 2 * sum(date is not None for date in dates.values()) >= len(values):
        message = "Some values are not valid dates, so this column is kept as text."
        return [warn("mixed_values", message, lambda v: v in dates and dates[v] is None)]
    return []


def _text_kind(values: list[str], present: int) -> ColumnKind:
    if len(values) <= MAX_CATEGORIES and 2 * len(values) <= present:
        return "categorical"
    return "text"
