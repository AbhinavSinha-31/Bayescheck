import math
from datetime import UTC, datetime

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.datasets.inference import (
    infer_column,
    infer_types,
    loses_digits,
    number_problem,
    parse_datetime,
)
from app.datasets.models import MAX_POSITIONS, ColumnKind
from app.datasets.parsing import parse_delimited


def codes(cells: list[str]) -> list[str]:
    return [warning.code for warning in infer_column("x", cells).warnings]


@pytest.mark.parametrize(
    ("cells", "kind"),
    [
        (["1", "-2", "+3.5", ".5", "4.", "1e-3", " 7 ", "0", "-0.0"], "numeric"),
        (["0", "1", "1", "0"], "numeric"),
        (["true", "FALSE", "True"], "boolean"),
        (["2026-01-02", "2024-02-29"], "datetime"),
        (["2026-01-02T03:04:05Z", "2026-01-02 03:04+05:30"], "datetime"),
        (["yes", "no", "yes", "no"], "categorical"),
        (["one", "two", "three"], "text"),
        (["", "NA", "null"], "empty"),
    ],
)
def test_clear_columns(cells: list[str], kind: ColumnKind) -> None:
    column = infer_column("x", cells)
    assert (column.kind, column.warnings) == (kind, ())


def test_missing_values_do_not_change_the_type_and_are_counted_by_marker() -> None:
    column = infer_column("x", ["1", "", " ", "NA", "2"])
    assert (column.kind, column.missing, column.distinct) == ("numeric", 3, 2)
    assert column.missing_markers == {"": 2, "NA": 1}


def test_the_word_none_is_a_value() -> None:
    column = infer_column("x", ["None", "mild", "None", "mild"])
    assert (column.missing, column.kind, column.warnings) == (0, "categorical", ())


def test_written_markers_in_text_are_pointed_out() -> None:
    column = infer_column("country", ["NA", "ZA", "", "NA", "ZA"])
    (warning,) = column.warnings
    assert (warning.code, warning.count, warning.rows) == ("missing_markers", 2, (1, 4))


@pytest.mark.parametrize(
    ("cells", "code", "rows"),
    [
        (["007", "10", "12"], "leading_zeros", (1,)),
        (["1", "9007199254740993", ""], "large_integers", (2,)),
        (["1", "2", "1e999"], "out_of_range", (3,)),
        (["34", "unknown", "51", "n.a."], "mixed_values", (2, 4)),
        (["1", "inf", "2"], "mixed_values", (2,)),
        (["1,000", "5", "6"], "mixed_values", (1,)),
        (["2026-01-02", "2026-13-02", "2026-01-03", "soon"], "mixed_values", (2, 4)),
        (["01/02/2026", "13/02/2026"], "ambiguous_dates", (1, 2)),
        (["31.12.2026", "01.01.2027"], "ambiguous_dates", (1, 2)),
        (["2026-01-02T00:00Z", "2026-01-02"], "mixed_time_zones", (2,)),
    ],
)
def test_unsafe_columns_stay_text_and_say_why(
    cells: list[str], code: str, rows: tuple[int, ...]
) -> None:
    column = infer_column("x", cells)
    assert column.kind == "text"
    assert [(w.code, w.rows, w.count) for w in column.warnings] == [(code, rows, len(rows))]


def test_every_reason_is_reported() -> None:
    assert codes(["007", "9007199254740993"]) == ["leading_zeros", "large_integers"]


def test_ordinary_text_with_a_few_numbers_has_no_warning() -> None:
    assert codes(["12", "High Street", "Mill Lane", "Station Road"]) == []


def test_positions_are_capped_but_the_count_is_not() -> None:
    column = infer_column("x", ["1", "2", "3"] + ["?"] * 100)
    assert (len(column.warnings[0].rows), column.warnings[0].count) == (MAX_POSITIONS, 100)


def test_numbers_with_too_many_digits_are_flagged_but_usable() -> None:
    column = infer_column("x", ["0.1", "0.12345678901234567890", ""])
    assert column.kind == "numeric"
    assert [(w.code, w.rows) for w in column.warnings] == [("reduced_precision", (2,))]


@pytest.mark.parametrize(
    ("value", "problem"),
    [
        ("9007199254740992", None),
        ("-9007199254740992", None),
        ("9007199254740993", "large_integers"),
        ("-9007199254740993", "large_integers"),
        ("9007199254740993.0", "large_integers"),
        ("1" * 5000, "large_integers"),
        ("1e300", None),
        ("1e-999", "out_of_range"),
        ("0e-999", None),
        ("0.5", None),
        ("-07", "leading_zeros"),
        ("00", "leading_zeros"),
        ("", "not_a_number"),
        (".", "not_a_number"),
        ("e5", "not_a_number"),
        ("1_000", "not_a_number"),
        ("0x10", "not_a_number"),
        ("nan", "not_a_number"),
        ("\u0661\u0662", "not_a_number"),
    ],
)
def test_number_rules(value: str, problem: str | None) -> None:
    assert number_problem(value) == problem


@pytest.mark.parametrize(
    "value",
    [
        "2026-1-2",
        "20260102",
        "2026-02-29",
        "2026-W01-1",
        "2026-01-02T24:00",
        "2026-01-02T10",
        "2026-01-02T10:00:00.1234567",
        "0000-01-01",
        "02-01-2026",
    ],
)
def test_other_date_forms_are_not_read_as_dates(value: str) -> None:
    assert parse_datetime(value) is None


def test_datetime_value() -> None:
    assert parse_datetime("2026-01-02T03:04:05Z") == datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)


@given(st.integers())
def test_accepted_integers_are_exact(number: int) -> None:
    if number_problem(str(number)) is None:
        assert int(float(str(number))) == number
    else:
        assert abs(number) > 2**53


@given(st.floats(allow_nan=False, allow_infinity=False))
def test_every_finite_float_is_accepted_without_loss(number: float) -> None:
    text = repr(number)
    if number_problem(text) is None:
        assert math.isfinite(float(text))
        assert not loses_digits(text)
    else:
        assert abs(number) > 2**53


@given(st.from_regex(r"\A[0-9]{1,18}(\.[0-9]{1,20})?\Z"))
def test_shortcut_for_ordinary_numbers_agrees_with_the_full_check(value: str) -> None:
    # An explicit plus sign bypasses the shortcut and does not change the number.
    assert number_problem(value) == number_problem(f"-{value}") == number_problem(f"+{value}")


def test_shortcut_does_not_hide_underflow() -> None:
    assert number_problem("0." + "0" * 400 + "1") == "out_of_range"


@given(st.lists(st.text(max_size=12), min_size=1, max_size=20))
def test_any_text_can_be_classified(cells: list[str]) -> None:
    column = infer_column("x", cells)
    assert 0 <= column.missing <= len(cells)
    assert (column.kind == "empty") == (column.missing == len(cells))
    assert all(1 <= row <= len(cells) for w in column.warnings for row in w.rows)


def test_inference_leaves_the_cells_alone() -> None:
    table = parse_delimited(b"id,when,score\n007,01/02/2026, 1.50\n008,02/02/2026,NA\n")
    before = table.columns
    kinds = {column.name: column.kind for column in infer_types(table)}
    assert kinds == {"id": "text", "when": "text", "score": "numeric"}
    assert (
        table.columns == before == (("007", "008"), ("01/02/2026", "02/02/2026"), (" 1.50", "NA"))
    )
