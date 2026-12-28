"""Describes each column with pandas. Cells are read, never changed.

Definitions: the standard deviation divides by n - 1. Quartiles interpolate linearly between
neighbouring values. Skewness and excess kurtosis are the bias-adjusted sample versions, which are
0 for a normal distribution. A statistic that is undefined is ``None`` with a reason, never 0.
"""

import math
from collections.abc import Sequence
from datetime import datetime
from typing import cast

import numpy as np
import pandas as pd

from app.datasets.inference import is_missing, parse_datetime
from app.datasets.models import (
    BooleanProfile,
    CategoricalProfile,
    CategoryCount,
    ColumnProfile,
    ColumnType,
    DatetimeProfile,
    NumericProfile,
    RawTable,
    TextProfile,
)

TOP_VALUES = 10


def profile_table(table: RawTable, types: Sequence[ColumnType]) -> tuple[ColumnProfile, ...]:
    return tuple(
        profile_column(column, cells) for column, cells in zip(types, table.columns, strict=True)
    )


def profile_column(column: ColumnType, cells: Sequence[str]) -> ColumnProfile:
    """Profile a column as the type it was given. The type is not reconsidered here."""
    present = [value for value in cells if not is_missing(value)]
    distinct = column.distinct
    unavailable: dict[str, str] = {}
    numeric = boolean = dates = categorical = text = None
    match column.kind:
        case "numeric":
            numbers = pd.Series(np.fromiter(map(float, present), dtype="float64"))
            distinct = numbers.nunique()
            numeric, unavailable = _numeric(numbers)
        case "boolean":
            flags = pd.Series([value.strip().lower() == "true" for value in present], dtype="bool")
            distinct = flags.nunique()
            boolean = _boolean(flags)
        case "datetime":
            instants = _instants(present)
            distinct = instants.nunique()
            dates = _datetime(instants, present)
        case "categorical":
            categorical = _categorical(present)
        case "text":
            lengths = pd.Series([len(value) for value in present], dtype="int64")
            text = TextProfile(shortest=int(lengths.min()), longest=int(lengths.max()))
        case "empty":
            pass
    return ColumnProfile(
        name=column.name,
        kind=column.kind,
        count=len(present),
        missing=column.missing,
        missing_percent=_percent(column.missing, len(cells)),
        distinct=distinct,
        unavailable=unavailable,
        numeric=numeric,
        boolean=boolean,
        datetime=dates,
        categorical=categorical,
        text=text,
    )


def _instants(present: list[str]) -> "pd.Series[pd.Timestamp]":
    # Everything is compared in UTC. Dates without a time zone are compared as written.
    dates = cast(list[datetime], [parse_datetime(value) for value in present])
    return pd.Series(pd.to_datetime(dates, utc=True))


def _percent(part: int, whole: int) -> float:
    return 100 * part / whole


def _numeric(numbers: "pd.Series[float]") -> tuple[NumericProfile, dict[str, str]]:
    low, high = float(numbers.min()), float(numbers.max())
    count = len(numbers)

    # Squares and cubes of very large or small numbers do not fit in a float. Scaling by a power
    # of two avoids that without rounding. The exception is a number some 300 digits smaller than
    # the largest one, which is too small to affect these results.
    exponent = math.frexp(max(abs(low), abs(high)))[1]
    scaled = pd.Series(np.ldexp(numbers.to_numpy(), -exponent))
    # Spread and shape do not depend on where zero is. Measuring from the smallest value keeps
    # them accurate when the numbers are large and close together.
    centred = scaled - scaled.min()

    def restore(value: float) -> float | None:
        try:
            return math.ldexp(value, exponent)
        except OverflowError:
            return None

    def quantile(q: float) -> float:
        with np.errstate(over="ignore", invalid="ignore"):
            value = float(numbers.quantile(q, interpolation="linear"))
        if math.isfinite(value):
            return value
        # The gap between two huge neighbours did not fit. The value between them does.
        return math.ldexp(float(scaled.quantile(q, interpolation="linear")), exponent)

    unavailable: dict[str, str] = {}
    if low == high:
        # Exact by definition. Summing and dividing could add a rounding error.
        mean: float | None = low
        std: float | None = 0.0
    else:
        mean = restore(float(scaled.mean()))
        std = restore(float(centred.std(ddof=1)))
        if std is None:
            unavailable["std"] = "The result is too large to represent."
    if count < 2:
        std = None
        unavailable["std"] = "At least 2 values are needed."

    shape: dict[str, float | None] = {"skewness": None, "kurtosis": None}
    for name, needed in (("skewness", 3), ("kurtosis", 4)):
        if count < needed:
            unavailable[name] = f"At least {needed} values are needed."
        elif low == high:
            unavailable[name] = "All values are the same."
        else:
            value = float(cast(float, centred.skew() if name == "skewness" else centred.kurt()))
            if math.isfinite(value):
                shape[name] = value
            else:
                unavailable[name] = "This could not be calculated reliably."

    return NumericProfile(
        # Adding 0.0 turns negative zero into zero.
        mean=None if mean is None else mean + 0.0,
        std=std,
        min=low + 0.0,
        q1=quantile(0.25) + 0.0,
        median=quantile(0.5) + 0.0,
        q3=quantile(0.75) + 0.0,
        max=high + 0.0,
        skewness=shape["skewness"],
        kurtosis=shape["kurtosis"],
        zeros=int((numbers == 0).sum()),
        negatives=int((numbers < 0).sum()),
    ), unavailable


def _boolean(flags: "pd.Series[bool]") -> BooleanProfile:
    true_count = int(flags.sum())
    false_count = len(flags) - true_count
    return BooleanProfile(
        true_count=true_count,
        true_percent=_percent(true_count, len(flags)),
        false_count=false_count,
        false_percent=_percent(false_count, len(flags)),
    )


def _datetime(instants: "pd.Series[pd.Timestamp]", present: list[str]) -> DatetimeProfile:
    return DatetimeProfile(
        earliest=present[int(instants.argmin())].strip(),
        latest=present[int(instants.argmax())].strip(),
        range_seconds=(instants.max() - instants.min()).total_seconds(),
    )


def _categorical(present: list[str]) -> CategoricalProfile:
    counts = pd.Series(present, dtype="object").value_counts()
    # Ties are ordered by value, so the same data always gives the same list.
    ordered = sorted(
        ((str(value), int(n)) for value, n in counts.items()), key=lambda item: (-item[1], item[0])
    )
    top, rest = ordered[:TOP_VALUES], ordered[TOP_VALUES:]
    return CategoricalProfile(
        top=tuple(CategoryCount(value, n, _percent(n, len(present))) for value, n in top),
        other_values=len(rest),
        other_count=sum(n for _, n in rest),
    )
