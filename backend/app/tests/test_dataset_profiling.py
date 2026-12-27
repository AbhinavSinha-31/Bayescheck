import math
import statistics
from fractions import Fraction

import numpy as np
import pandas as pd
import pytest
from hypothesis import given
from hypothesis import strategies as st
from scipy import stats  # type: ignore[import-untyped]

from app.datasets.inference import infer_column, infer_types
from app.datasets.models import CategoryCount, ColumnProfile, NumericProfile
from app.datasets.parsing import parse_delimited
from app.datasets.profiling import TOP_VALUES, profile_column, profile_table


def profile(cells: list[str]) -> ColumnProfile:
    return profile_column(infer_column("x", cells), cells)


def numeric(cells: list[str]) -> NumericProfile:
    result = profile(cells).numeric
    assert result is not None
    return result


def test_numeric_profile_matches_a_worked_example() -> None:
    # Mean 40/8 = 5. Squared deviations sum to 32, cubed to 42, fourth powers to 356.
    # g1 = (42/8) / 4^1.5 = 0.65625, adjusted by sqrt(8*7)/6.
    # g2 = (356/8) / 4^2 - 3 = -0.21875, adjusted to 7/(6*5) * (9*g2 + 6) = 0.940625.
    # Quartiles are at positions 1.75, 3.5 and 5.25 of the sorted values, counting from 0.
    result = numeric(["2", "4", "4", "4", "5", "5", "7", "9"])
    assert result.mean == 5
    assert result.std == pytest.approx(math.sqrt(32 / 7), rel=1e-15)
    assert (result.min, result.q1, result.median, result.q3, result.max) == (2, 4, 4.5, 5.5, 9)
    assert result.skewness == pytest.approx(0.65625 * math.sqrt(56) / 6, rel=1e-14)
    assert result.kurtosis == pytest.approx(0.940625, rel=1e-14)
    assert (result.zeros, result.negatives) == (0, 0)


def test_counts_include_missing_zero_and_negative_values() -> None:
    result = profile(["0", "-1", "", "-0.0", "NA", "2.0", "2", "-3"])
    assert (result.count, result.missing, result.missing_percent) == (6, 2, 25)
    # 0 and -0.0 are the same number, and so are 2 and 2.0.
    assert result.distinct == 4
    assert result.numeric is not None
    assert (result.numeric.zeros, result.numeric.negatives) == (2, 2)


def test_missing_values_do_not_affect_statistics() -> None:
    assert numeric(["1", "", "2", "NA", "6"]) == numeric(["1", "2", "6"])


def test_numeric_profile_matches_independent_libraries() -> None:
    values = np.random.default_rng(7).lognormal(size=5_000) - 1
    cells = [repr(float(v)) for v in values]
    result = numeric(cells)
    series = pd.Series(values)

    # Direct pandas calls agree to the limits of rounding.
    expected = [series.mean(), series.std(), series.min(), *series.quantile([0.25, 0.5, 0.75])]
    expected += [series.max(), series.skew(), series.kurt()]
    actual = [result.mean, result.std, result.min, result.q1, result.median, result.q3]
    actual += [result.max, result.skewness, result.kurtosis]
    assert actual == pytest.approx(expected, rel=1e-13)

    # The standard library and SciPy use different code.
    data = values.tolist()
    assert result.mean == pytest.approx(statistics.fmean(data), rel=1e-12)
    assert result.std == pytest.approx(statistics.stdev(data), rel=1e-12)
    quartiles = statistics.quantiles(data, n=4, method="inclusive")
    assert [result.q1, result.median, result.q3] == pytest.approx(quartiles, rel=1e-12)
    assert result.skewness == pytest.approx(stats.skew(values, bias=False), rel=1e-10)
    assert result.kurtosis == pytest.approx(stats.kurtosis(values, bias=False), rel=1e-10)


@given(st.lists(st.integers(-1000, 1000), min_size=4, max_size=40).filter(lambda v: len({*v}) > 1))
def test_numeric_profile_matches_exact_arithmetic(values: list[int]) -> None:
    n = len(values)
    mean = Fraction(sum(values), n)
    m2, m3, m4 = (sum((v - mean) ** power for v in values) / n for power in (2, 3, 4))
    result = numeric([str(v) for v in values])
    assert result.mean == pytest.approx(float(mean), rel=1e-12, abs=1e-12)
    assert result.std == pytest.approx(math.sqrt(m2 * n / (n - 1)), rel=1e-12)
    skewness = float(m3) / float(m2) ** 1.5 * math.sqrt(n * (n - 1)) / (n - 2)
    assert result.skewness == pytest.approx(skewness, rel=1e-8, abs=1e-8)
    kurtosis = Fraction(n - 1, (n - 2) * (n - 3)) * ((n + 1) * (m4 / m2**2 - 3) + 6)
    assert result.kurtosis == pytest.approx(float(kurtosis), rel=1e-8, abs=1e-8)


@pytest.mark.parametrize("scale", ["e-300", "e-160", "e-9", "e160", "e300"])
def test_very_large_and_small_numbers_keep_their_shape(scale: str) -> None:
    plain = numeric(["1", "2", "3", "4", "10"])
    result = numeric([f"{v}{scale}" for v in ("1", "2", "3", "4", "10")])
    factor = float(f"1{scale}")
    assert result.skewness == pytest.approx(plain.skewness, rel=1e-12)
    assert result.kurtosis == pytest.approx(plain.kurtosis, rel=1e-12)
    assert plain.std is not None
    assert result.std == pytest.approx(plain.std * factor, rel=1e-12)


def test_result_that_does_not_fit_is_unavailable_not_infinite() -> None:
    result = profile(["-1.7e308", "1.7e308"])
    assert result.numeric is not None
    assert (result.numeric.mean, result.numeric.median) == (0, 0)
    assert result.numeric.std is None
    assert result.unavailable["std"] == "The result is too large to represent."


def test_quartiles_between_huge_numbers_of_opposite_sign() -> None:
    result = numeric(["-1.6e308", "1.6e308"])
    assert (result.q1, result.median, result.q3) == (-0.8e308, 0, 0.8e308)


def test_tiny_numbers_beside_a_huge_one_are_exact() -> None:
    result = numeric(["2.371422e+80", "-2.685131e-228", "-2.685131e-228"])
    assert (result.min, result.q1, result.median) == (-2.685131e-228,) * 3


def test_constant_column() -> None:
    result = profile(["0.1"] * 7)
    assert result.numeric is not None
    assert (result.numeric.mean, result.numeric.std, result.distinct) == (0.1, 0, 1)
    assert (result.numeric.skewness, result.numeric.kurtosis) == (None, None)
    reason = "All values are the same."
    assert result.unavailable == {"skewness": reason, "kurtosis": reason}


@pytest.mark.parametrize(
    ("cells", "unavailable"),
    [
        (["5"], {"std", "skewness", "kurtosis"}),
        (["5", "6"], {"skewness", "kurtosis"}),
        (["5", "6", "8"], {"kurtosis"}),
        (["5", "6", "8", "9"], set()),
    ],
)
def test_small_columns_say_what_cannot_be_calculated(
    cells: list[str], unavailable: set[str]
) -> None:
    result = profile(cells)
    assert set(result.unavailable) == unavailable
    for name in ("std", "skewness", "kurtosis"):
        assert (getattr(result.numeric, name) is None) == (name in unavailable)


def test_spread_is_accurate_when_numbers_differ_only_in_their_last_digits() -> None:
    # One value in four is higher by 2^-52, so the standard deviation is half of that and the
    # shape is that of 0, 0, 0, 1. Working from the rounded mean would be 15% off.
    result = numeric(["1", "1", "1", "1.0000000000000002"])
    assert result.std == 2**-53
    assert result.skewness == pytest.approx(2, rel=1e-14)
    assert result.kurtosis == pytest.approx(4, rel=1e-14)


def test_shape_that_pandas_cannot_calculate_is_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pd.Series, "skew", lambda _: math.nan)
    result = profile(["1", "2", "3", "5"])
    assert result.numeric is not None
    assert result.numeric.skewness is None
    assert result.unavailable == {"skewness": "This could not be calculated reliably."}


def test_negative_zero_is_reported_as_zero() -> None:
    result = numeric(["-0.0", "-0.0"])
    numbers = (result.mean, result.min, result.median, result.max)
    assert [math.copysign(1, n) for n in numbers if n is not None] == [1, 1, 1, 1]


def test_boolean_profile() -> None:
    result = profile(["true", "FALSE", "True", "", "TRUE"])
    assert (result.kind, result.count, result.distinct) == ("boolean", 4, 2)
    assert result.boolean is not None
    assert (result.boolean.true_count, result.boolean.true_percent) == (3, 75)
    assert (result.boolean.false_count, result.boolean.false_percent) == (1, 25)


def test_datetime_profile() -> None:
    result = profile(["2026-03-01", "2024-02-28", "", "2024-03-01"])
    assert (result.kind, result.count, result.distinct) == ("datetime", 3, 3)
    assert result.datetime is not None
    assert (result.datetime.earliest, result.datetime.latest) == ("2024-02-28", "2026-03-01")
    # 2024 is a leap year: 2 days to 1 March, then two years of 365 days.
    assert result.datetime.range_seconds == (2 + 730) * 86_400


def test_time_zones_are_compared_as_instants_and_shown_as_written() -> None:
    # 01:00+05:30 is 19:30 UTC on the previous day, so it is the earliest.
    result = profile(["2026-01-01T00:00Z", "2026-01-01T01:00+05:30", "2025-12-31T19:30Z"])
    assert result.distinct == 2
    assert result.datetime is not None
    assert result.datetime.earliest == "2026-01-01T01:00+05:30"
    assert result.datetime.range_seconds == 4.5 * 3600


def test_extreme_dates() -> None:
    result = profile(["0001-01-01T00:00+05:30", "9999-12-31T23:59:59.999999Z"])
    assert result.datetime is not None
    assert result.datetime.earliest == "0001-01-01T00:00+05:30"
    assert result.datetime.range_seconds > 3.15e11


def test_categorical_profile_lists_the_top_values_and_counts_the_rest() -> None:
    # Values a to l occur 13, 12, ... 2 times: 90 in total, of which k and l make up 3 + 2.
    letters = "abcdefghijkl"
    cells = [letter for i, letter in enumerate(letters) for _ in range(13 - i)]
    result = profile([*reversed(cells), ""])
    assert (result.kind, result.count, result.distinct) == ("categorical", 90, 12)
    assert result.categorical is not None
    assert len(result.categorical.top) == TOP_VALUES
    assert result.categorical.top[0] == CategoryCount("a", 13, 100 * 13 / 90)
    assert (result.categorical.other_values, result.categorical.other_count) == (2, 5)


def test_ties_do_not_depend_on_row_order() -> None:
    cells = ["b", "a", "c"] * 2
    first, second = profile(cells).categorical, profile(cells[::-1]).categorical
    assert first == second
    assert first is not None
    assert [entry.value for entry in first.top] == ["a", "b", "c"]


def test_categories_are_not_trimmed_or_merged() -> None:
    result = profile(["Yes", "yes", "Yes ", "Yes", "yes", "Yes "])
    assert result.categorical is not None
    assert [entry.value for entry in result.categorical.top] == ["Yes", "Yes ", "yes"]


def test_text_profile() -> None:
    result = profile(["naïve", "a", "", "two words"])
    assert (result.kind, result.count, result.distinct) == ("text", 3, 3)
    assert result.text is not None
    assert (result.text.shortest, result.text.longest) == (1, 9)


def test_empty_column() -> None:
    result = profile(["", "NA", " "])
    assert (result.kind, result.count, result.missing, result.distinct) == ("empty", 0, 3, 0)
    assert result.missing_percent == 100
    sections = (result.numeric, result.boolean, result.datetime, result.categorical, result.text)
    assert sections == (None, None, None, None, None)


@pytest.mark.parametrize(
    "cells",
    [
        ["007", "008", "010"],
        ["1", "2", "9007199254740993"],
        ["1", "2", "unknown"],
        ["01/02/2026", "02/03/2026", "04/05/2026"],
    ],
    ids=["ids", "large-integers", "mixed", "ambiguous-dates"],
)
def test_columns_kept_as_text_get_no_calculated_statistics(cells: list[str]) -> None:
    result = profile(cells)
    assert result.kind == "text"
    assert result.text is not None
    assert (result.numeric, result.datetime) == (None, None)


def test_profiling_a_table_leaves_it_unchanged_and_is_repeatable() -> None:
    data = b"id,score,when,ok\n007, 1.50,2026-01-02,true\n008,NA,2026-01-03,FALSE\n"
    table = parse_delimited(data)
    types = infer_types(table)
    first = profile_table(table, types)
    assert [column.kind for column in first] == ["text", "numeric", "datetime", "boolean"]
    assert first == profile_table(table, types)
    assert table == parse_delimited(data)


@given(st.lists(st.floats(allow_nan=False, allow_infinity=False), min_size=1, max_size=20))
def test_no_result_is_ever_infinite_or_unexplained(values: list[float]) -> None:
    cells = [f"{value:e}" for value in values]
    result = profile(cells)
    if result.numeric is None:
        return
    for name, value in vars(result.numeric).items():
        assert (value is None) == (name in result.unavailable)
        assert value is None or math.isfinite(value)
    ordered = [result.numeric.min, result.numeric.q1, result.numeric.median]
    ordered += [result.numeric.q3, result.numeric.max]
    assert ordered == sorted(ordered)
