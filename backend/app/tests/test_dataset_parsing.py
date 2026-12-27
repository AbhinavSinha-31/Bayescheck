import csv
import io
import tracemalloc

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.datasets import parsing
from app.datasets.models import MAX_POSITIONS, DatasetError, Limits
from app.datasets.parsing import DELIMITERS, Delimiter, ParseOptions, parse_delimited


def rejected(data: bytes, options: ParseOptions | None = None) -> DatasetError:
    with pytest.raises(DatasetError) as caught:
        parse_delimited(data, options)
    return caught.value


def test_cells_are_kept_exactly_as_written() -> None:
    data = (
        b"id,amount,when,note\r\n"
        b"007, 1.50 ,01/02/2026,None\r\n"
        b'9007199254740993,1e3,2026-01-02,"a ""quoted"", b\r\nsecond line"\r\n'
        b"010,NA,,TRUE\r\n"
    )
    table = parse_delimited(data)
    assert table.names == ("id", "amount", "when", "note")
    assert table.columns == (
        ("007", "9007199254740993", "010"),
        (" 1.50 ", "1e3", "NA"),
        ("01/02/2026", "2026-01-02", ""),
        ("None", 'a "quoted", b\r\nsecond line', "TRUE"),
    )
    assert (table.row_count, table.delimiter, table.encoding) == (3, ",", "utf-8")
    assert table.warnings == ()


@pytest.mark.parametrize("ending", ["\n", "\r\n", "\r"])
@pytest.mark.parametrize("final", [True, False])
def test_every_line_ending_works(ending: str, final: bool) -> None:
    text = ending.join(["a,b", "1,2", "3,4"]) + (ending if final else "")
    assert parse_delimited(text.encode()).columns == (("1", "3"), ("2", "4"))


@pytest.mark.parametrize("delimiter", DELIMITERS)
def test_delimiter_is_detected(delimiter: Delimiter) -> None:
    table = parse_delimited(f"a{delimiter}b\n1{delimiter}2\n".encode())
    assert table.delimiter == delimiter
    assert table.names == ("a", "b")


def test_decimal_commas_do_not_confuse_detection() -> None:
    table = parse_delimited(b"x;y\n1,5;2,5\n3;4\n")
    assert table.delimiter == ";"
    assert table.columns == (("1,5", "3"), ("2,5", "4"))


def test_unclear_delimiter_is_refused_until_chosen() -> None:
    data = b"a;b,c\n1;2,3\n"
    assert rejected(data).code == "ambiguous_delimiter"
    assert parse_delimited(data, ParseOptions(delimiter=";")).columns == (("1",), ("2,3",))


@pytest.mark.parametrize("data", [b"", b" \r\n\t\n", b"\xef\xbb\xbf", b'"  "\n'])
def test_empty_file_is_rejected(data: bytes) -> None:
    assert rejected(data).code == "empty_file"


def test_header_without_rows_is_rejected() -> None:
    assert rejected(b"a,b\n\n").code == "no_rows"


@pytest.mark.parametrize(
    "header", ["a,b,a", "a,b, a ", "caf\u00e9,b,cafe\u0301"], ids=["same", "spaces", "unicode"]
)
def test_duplicate_names_are_rejected_not_renamed(header: str) -> None:
    error = rejected(f"{header}\n1,2,3\n".encode())
    assert error.code == "duplicate_columns"
    assert error.issues[0].message.startswith("Columns 1, 3 have the same name")


def test_names_that_differ_only_in_case_are_allowed() -> None:
    assert parse_delimited(b"a,A\n1,2\n").names == ("a", "A")


def test_blank_name_gets_a_visible_label_and_a_warning() -> None:
    table = parse_delimited(b",x,Unnamed column 1\n0,5,6\n")
    assert table.names == ("Unnamed column 1 (blank)", "x", "Unnamed column 1")
    assert [(w.code, w.column) for w in table.warnings] == [
        ("unnamed_column", "Unnamed column 1 (blank)")
    ]


def test_spaces_in_a_name_are_kept_with_a_warning() -> None:
    table = parse_delimited(b"a , b\n1,2\n")
    assert table.names == ("a ", " b")
    assert [w.code for w in table.warnings] == ["spaces_in_name", "spaces_in_name"]


def test_uneven_rows_are_rejected_with_their_lines() -> None:
    error = rejected(b'a,b\n"x\ny",2\n3\n4,5,6\n7,8\n')
    assert error.code == "inconsistent_rows"
    assert [(i.location, i.message) for i in error.issues] == [
        ("line 4", "Expected 2 values but found 1."),
        ("line 5", "Expected 2 values but found 3."),
    ]


def test_rows_that_are_all_too_long_do_not_shift_columns() -> None:
    assert rejected(b"a,b\n1,2,3\n4,5,6\n").total == 2


def test_the_number_of_listed_problems_is_capped_but_the_total_is_not() -> None:
    error = rejected(b"a,b\n" + b"1\n" * 500)
    assert (len(error.issues), error.total) == (MAX_POSITIONS, 500)


def test_errors_do_not_contain_cell_values() -> None:
    error = rejected(b"a,b\nprivate-value\n1,2\n")
    assert "private-value" not in repr(error.issues)


@pytest.mark.parametrize("body", [b'"1,2\n3,4\n', b'"1"x,2\n', b'"1" ,2\n'])
def test_broken_quotes_are_rejected_at_their_line(body: bytes) -> None:
    error = rejected(b"a,b\n0,0\n" + body)
    assert (error.code, error.issues[0].location) == ("malformed_quotes", "line 3")


def test_quotation_mark_inside_an_unquoted_cell_is_kept() -> None:
    assert parse_delimited(b'size,n\n5" pipe,1\n').columns[0] == ('5" pipe',)


def test_very_long_cell_is_rejected() -> None:
    assert rejected(b"a,b\n1," + b"x" * 200_000 + b"\n").code == "cell_too_long"


def test_blank_lines_are_skipped_and_reported() -> None:
    table = parse_delimited(b"\na,b\n1,2\n\n  \n3,4\n\n")
    assert table.columns == (("1", "3"), ("2", "4"))
    (warning,) = table.warnings
    assert (warning.code, warning.count, warning.lines) == ("blank_lines_skipped", 4, (1, 4, 5, 7))


def test_row_of_empty_cells_is_data() -> None:
    assert parse_delimited(b"a,b\n,\n1,2\n").columns == (("", "1"), ("", "2"))


def test_blank_line_in_a_single_column_is_a_missing_value() -> None:
    table = parse_delimited(b"a\n1\n\n3\n")
    assert table.columns == (("1", "", "3"),)
    assert [(w.code, w.lines) for w in table.warnings] == [("blank_lines_as_missing", (3,))]


@pytest.mark.parametrize(
    ("codec", "expected"),
    [("utf-8", "utf-8"), ("utf-8-sig", "utf-8"), ("utf-16", "utf-16")],
)
def test_unicode_is_read_and_the_marker_is_not_part_of_the_name(codec: str, expected: str) -> None:
    table = parse_delimited("naïve,b\nπ,2\n".encode(codec))
    assert table.names == ("naïve", "b")
    assert table.columns[0] == ("π",)
    assert table.encoding == expected


def test_other_encodings_are_not_guessed() -> None:
    data = "a,b\n1,2\ncafé,€\n".encode("windows-1252")
    error = rejected(data)
    assert (error.code, error.issues[0].location) == ("invalid_encoding", "line 3")
    table = parse_delimited(data, ParseOptions(encoding="windows-1252"))
    assert table.columns == (("1", "café"), ("2", "€"))


def test_bytes_undefined_in_the_chosen_encoding_are_rejected() -> None:
    options = ParseOptions(encoding="windows-1252")
    assert rejected(b"a,b\n\x81,2\n", options).code == "invalid_encoding"


def test_chosen_encoding_cannot_contradict_the_file() -> None:
    options = ParseOptions(encoding="latin-1")
    assert rejected(b"\xef\xbb\xbfa,b\n1,2\n", options).code == "encoding_conflict"


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"a,b\n1\x00,2\n", "not_text"),
        (b"PK\x03\x04\x14\x00\x06\x00", "not_text"),
        ("a,b\n1\x00,2\n".encode("utf-16"), "not_text"),
        ("a,b\n1,2\n".encode("utf-16-le"), "not_text"),
        ("a,b\n1,2\n".encode("utf-32"), "unsupported_encoding"),
        (b"\xff\xfea", "invalid_encoding"),
    ],
)
def test_files_that_are_not_supported_text(data: bytes, code: str) -> None:
    assert rejected(data).code == code


@pytest.mark.parametrize(
    ("limits", "code"),
    [
        (Limits(max_bytes=11), "too_large"),
        (Limits(max_cells=3), "too_many_cells"),
        (Limits(max_columns=1), "too_many_columns"),
    ],
)
def test_limits(limits: Limits, code: str) -> None:
    data = b"a,b\n1,2\n3,4\n"
    with pytest.raises(DatasetError) as caught:
        parse_delimited(data, limits=limits)
    assert caught.value.code == code


def test_a_file_exactly_at_every_limit_is_accepted() -> None:
    data = b"a,b\n1,2\n3,4\n"
    limits = Limits(max_bytes=len(data), max_cells=4, max_columns=2)
    assert parse_delimited(data, limits=limits).row_count == 2


def test_reading_does_not_copy_the_file_several_times() -> None:
    # Few long cells, so almost all memory used is for text. StringIO alone would add 4 times
    # the size of the file.
    data = b"a,b\n" + (b"x" * 500 + b"," + b"y" * 500 + b"\n") * 3_000
    tracemalloc.start()
    try:
        table = parse_delimited(data)
        held, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert table.row_count == 3_000
    assert peak < 2 * len(data)
    assert held < 0.1 * len(data)


def test_equal_cells_share_one_string_and_similar_cells_do_not() -> None:
    table = parse_delimited(b"a,b\ncontrol,control\ncontrol,control \nControl,CONTROL\n")
    assert table.columns == (("control", "control", "Control"), ("control", "control ", "CONTROL"))
    assert table.columns[0][0] is table.columns[0][1] is table.columns[1][0]


def test_values_beyond_the_sharing_limit_are_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(parsing, "_MAX_SHARED_VALUES", 2)
    values = ["one", "two", "three", "one", "three", "four"]
    assert parse_delimited("\n".join(["a", *values]).encode()).columns == (tuple(values),)


@pytest.mark.parametrize("ending", ["\n", "\r\n", "\r"])
@pytest.mark.parametrize("codec", ["utf-8", "utf-16"])
def test_text_is_intact_where_the_file_is_read_in_blocks(ending: str, codec: str) -> None:
    # Different lengths move line endings and multi-byte characters across every block boundary.
    rows = [[str(i), "é😀" * (i % 7), f"line{ending}{i}"] for i in range(4_000)]
    lines = ["a,b,c", *(f'{a},{b},"{c}"' for a, b, c in rows)]
    table = parse_delimited(ending.join(lines).encode(codec))
    assert [list(row) for row in zip(*table.columns, strict=True)] == rows


cell = st.text(st.characters(exclude_characters="\x00", exclude_categories=["Cs"]), max_size=8)
tables = st.integers(1, 4).flatmap(
    lambda width: st.lists(st.lists(cell, min_size=width, max_size=width), min_size=1, max_size=6)
)


@given(rows=tables, delimiter=st.sampled_from(DELIMITERS))
def test_no_value_is_ever_lost_or_changed(rows: list[list[str]], delimiter: Delimiter) -> None:
    names = [f"c{i}" for i in range(len(rows[0]))]
    buffer = io.StringIO(newline="")
    csv.writer(buffer, delimiter=delimiter, quoting=csv.QUOTE_ALL).writerows([names, *rows])
    table = parse_delimited(buffer.getvalue().encode(), ParseOptions(delimiter=delimiter))
    assert table.names == tuple(names)
    assert [list(row) for row in zip(*table.columns, strict=True)] == rows


@given(st.one_of(st.binary(max_size=80), st.text('ab1,;"\n\r\t |', max_size=60).map(str.encode)))
def test_any_input_gives_a_table_or_a_clear_error(data: bytes) -> None:
    error = None
    try:
        table = parse_delimited(data)
    except DatasetError as caught:
        error = caught
    if error:
        assert error.issues
        assert error.total >= 1
    else:
        assert table.row_count >= 1
        assert len(table.names) == len(set(table.names)) == len(table.columns)
        assert {len(column) for column in table.columns} == {table.row_count}
