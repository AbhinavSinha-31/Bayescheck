import io
import zipfile
from datetime import date, datetime, time, timedelta
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from openpyxl.styles import numbers

from app.datasets import excel
from app.datasets.excel import SheetRequiredError, parse_workbook
from app.datasets.inference import infer_types
from app.datasets.models import DatasetError, DatasetWarning, Limits, RawTable
from app.datasets.profiling import profile_table
from app.tests.workbooks import MAIN, packed, raw, saved, table, text_row

HEADER = text_row(1, "a", "b")


def cells_of(parsed: RawTable) -> list[tuple[str, ...]]:
    return list(zip(*parsed.columns, strict=True))


def rejected(data: bytes, sheet: int | None = None, limits: Limits | None = None) -> DatasetError:
    with pytest.raises(DatasetError) as caught:
        parse_workbook(data, sheet, limits)
    return caught.value


def locations(error: DatasetError) -> list[str]:
    return [issue.location for issue in error.issues]


def warning(parsed: RawTable, code: str) -> DatasetWarning:
    (found,) = [w for w in parsed.warnings if w.code == code]
    return found


def column(cells: str, **options: Any) -> list[str]:
    """Read cells, given as XML, that stand below each other in the only column."""
    rows = "".join(
        f'<row r="{i}">{cell}</row>' for i, cell in enumerate(cells.split("\n"), start=2)
    )
    return list(parse_workbook(raw(text_row(1, "a") + rows, **options)).columns[0])


def test_reads_a_simple_table() -> None:
    parsed = parse_workbook(table(["name", "n", "ok"], ["é π 😀", 1, True], [" x ", -2.5, False]))
    assert parsed.names == ("name", "n", "ok")
    assert cells_of(parsed) == [("é π 😀", "1", "TRUE"), (" x ", "-2.5", "FALSE")]
    assert (parsed.sheet, parsed.sheet_name, parsed.warnings) == (1, "Sheet", ())
    assert (parsed.encoding, parsed.delimiter) == (None, None)
    assert [t.kind for t in infer_types(parsed)] == ["text", "numeric", "boolean"]


# Numbers


@pytest.mark.parametrize(
    ("stored", "shown"),
    [
        ("0.28999999999999998", "0.29"),
        ("64.200000000000003", "64.2"),
        ("0.30000000000000004", "0.30000000000000004"),
        ("1234567890123456789012", "1234567890123456789012"),
        ("0.12345678901234567891", "0.12345678901234567891"),
        ("-0", "-0"),
        ("5", "5"),
        ("1E3", "1000"),
        ("1.5E-7", "1.5e-07"),
        ("1E400", "1E400"),
        ("1E-400", "1E-400"),
        (" 7 ", "7"),
    ],
)
def test_numbers_keep_their_value(stored: str, shown: str) -> None:
    assert column(f"<c><v>{stored}</v></c>") == [shown]


@given(st.floats(allow_nan=False, allow_infinity=False))
def test_every_number_survives(number: float) -> None:
    for stored in (repr(number), f"{number:.17G}"):
        assert float(excel._number_text(stored)) == number


@pytest.mark.parametrize("stored", ["1_000", "NaN", "inf", "1,5", "0x1", "٣"])
def test_text_stored_as_a_number_is_damage(stored: str) -> None:
    assert rejected(raw(HEADER + f'<row r="2"><c><v>{stored}</v></c></row>')).code == (
        "malformed_workbook"
    )


def test_ids_stored_as_text_keep_their_zeros() -> None:
    parsed = parse_workbook(table(["id"], ["007"], ["12345678901234567890"]))
    assert parsed.columns == (("007", "12345678901234567890"),)


@pytest.mark.parametrize(
    ("number_format", "code"),
    [
        ("00000", "padded_numbers"),
        ("000-00-0000", "padded_numbers"),
        ("0.0%", "percentages"),
        ("0.00", None),
        ("#,##0", None),
        ("0", None),
        ("[Red]0;0", None),
        ("&quot;100%&quot;0", None),
    ],
)
def test_formats_that_change_the_meaning_are_reported(number_format: str, code: str | None) -> None:
    rows = text_row(1, "a") + '<row r="2"><c s="1"><v>5</v></c></row>'
    parsed = parse_workbook(raw(rows, formats=(number_format,)))
    assert parsed.columns == (("5",),)
    assert [(w.code, w.column, w.rows) for w in parsed.warnings] == (
        [(code, "a", (1,))] if code else []
    )


# Dates


def test_dates_and_times() -> None:
    def build(workbook: Any) -> None:
        sheet = workbook.active
        sheet.append(["day", "moment", "clock", "length"])
        sheet.append(
            [date(2026, 1, 31), datetime(2026, 1, 31, 13, 5, 6), time(13, 5), timedelta(hours=30)]
        )
        sheet.append([date(1900, 1, 1), datetime(2026, 2, 1), time(0), timedelta(seconds=1.5)])
        for cell in sheet["D"][1:]:
            cell.number_format = numbers.FORMAT_DATE_TIMEDELTA

    parsed = parse_workbook(saved(build))
    assert cells_of(parsed) == [
        ("2026-01-31", "2026-01-31 13:05:06", "13:05:00", "30:00:00"),
        ("1900-01-01", "2026-02-01 00:00:00", "00:00:00", "0:00:01.500"),
    ]
    types = infer_types(parsed)
    assert [t.kind for t in types] == ["datetime", "datetime", "text", "text"]
    profile = profile_table(parsed, types)[0].datetime
    assert profile is not None
    assert (profile.earliest, profile.latest) == ("1900-01-01", "2026-01-31")


@pytest.mark.parametrize(
    ("serial", "number_format", "shown"),
    [
        ("46053", "yyyy-mm-dd", "2026-01-31"),
        ("46053", "DD/MM/YYYY", "2026-01-31"),
        ("46053", "yyyy-mm-dd hh:mm", "2026-01-31 00:00:00"),
        ("46053.25", "d mmm yy", "2026-01-31 06:00:00"),
        # Rounding must not turn a second into the one before.
        ("46053.545208333329", "yyyy-mm-dd hh:mm:ss", "2026-01-31 13:05:06"),
        ("59", "yyyy-mm-dd", "1900-02-28"),
        ("61", "yyyy-mm-dd", "1900-03-01"),
        # These do not stand for a date, so the stored number is kept.
        ("60", "yyyy-mm-dd", "60"),
        ("0", "yyyy-mm-dd", "0"),
        ("-1", "yyyy-mm-dd", "-1"),
        ("99999999", "yyyy-mm-dd", "99999999"),
        ("1E300", "[h]:mm", "1e+300"),
        ("-0.5", "[h]:mm", "-12:00:00"),
        ("46053", "General", "46053"),
        ("5", "0 &quot;days&quot;", "5"),
    ],
)
def test_date_formats(serial: str, number_format: str, shown: str) -> None:
    assert column(f'<c s="1"><v>{serial}</v></c>', formats=(number_format,)) == [shown]


@pytest.mark.parametrize(
    ("identifier", "stored", "shown"),
    [
        (14, "46053", "2026-01-31"),
        (27, "46053", "2026-01-31"),
        (33, "0.5", "12:00:00"),
        (57, "46053", "2026-01-31"),
        (1, "46053", "46053"),
        (80, "46053", "46053"),
    ],
)
def test_built_in_formats(identifier: int, stored: str, shown: str) -> None:
    styles = f'<styleSheet xmlns="{MAIN}"><cellXfs><xf numFmtId="{identifier}"/></cellXfs>'
    data = raw(
        text_row(1, "a") + f'<row r="2"><c s="0"><v>{stored}</v></c></row>',
        extra={"xl/styles.xml": f"{styles}</styleSheet>".encode()},
    )
    assert parse_workbook(data).columns == ((shown,),)


def test_workbooks_that_count_from_1904() -> None:
    cell = '<c s="1"><v>44591</v></c>'
    assert column(cell, formats=("yyyy-mm-dd",), workbook='<workbookPr date1904="1"/>') == [
        "2026-01-31"
    ]


def test_iso_dates_are_kept_as_written() -> None:
    assert column('<c t="d"><v>2026-01-31T10:00:00</v></c>') == ["2026-01-31T10:00:00"]


# Text


def test_shared_text() -> None:
    strings = (
        "<si><t>plain</t></si>"
        "<si><r><t>rich </t></r><r><t>text</t></r></si>"
        '<si><t xml:space="preserve">漢字 </t><rPh sb="0" eb="1"><t>かんじ</t></rPh></si>'
        "<si><t>a_x000D_b _x005F_x0041_ _xD800_ &lt;i&gt;</t></si>"
        "<si/>"
    )
    cells = "\n".join(f'<c t="s"><v>{i}</v></c>' for i in range(4))
    assert column(cells, strings=strings) == [
        "plain",
        "rich text",
        "漢字 ",
        "a\rb _x0041_ _xD800_ <i>",
    ]


def test_text_that_looks_like_a_formula_stays_text() -> None:
    assert column('<c t="inlineStr"><is><t>=1+1</t></is></c>') == ["=1+1"]


def test_very_long_cells_are_refused() -> None:
    data = raw(HEADER + text_row(2, "x" * 200_000, "1"))
    assert rejected(data).code == "cell_too_long"


# Formulas


def test_saved_results_of_formulas_are_used_and_reported() -> None:
    rows = (
        HEADER
        + '<row r="2"><c><f>1+1</f><v>2</v></c><c t="str"><f>""</f><v></v></c></row>'
        + '<row r="3"><c><v>3</v></c><c t="str"><f t="shared" si="0"/><v>x</v></c></row>'
        + '<row r="4"><c t="e"><f>1/0</f><v>#DIV/0!</v></c><c t="b"><f>A2=2</f><v>1</v></c></row>'
    )
    parsed = parse_workbook(raw(rows))
    assert cells_of(parsed) == [("2", ""), ("3", "x"), ("#DIV/0!", "TRUE")]
    found = {(w.code, w.column): (w.count, w.rows) for w in parsed.warnings}
    assert found == {
        ("formula_results", "a"): (2, (1, 3)),
        ("formula_results", "b"): (3, (1, 2, 3)),
        ("error_values", "a"): (1, (3,)),
    }


def test_formulas_without_saved_results_are_refused() -> None:
    # openpyxl, like many programs that write workbooks, does not calculate formulas.
    rows: list[list[Any]] = [["a", "b"], *([i, f"=A{i}*2"] for i in range(2, 32))]
    error = rejected(table(*rows))
    assert (error.code, error.total, len(error.issues)) == ("formulas_without_results", 30, 20)
    assert locations(error)[:2] == ["cell B2", "cell B3"]
    assert "=A2" not in "".join(issue.message for issue in error.issues)


@pytest.mark.parametrize("cell", ["<c><f>1+1</f></c>", "<c><f>1+1</f><v/></c>", "<c><f/></c>"])
def test_no_form_of_missing_result_is_taken_for_an_empty_cell(cell: str) -> None:
    error = rejected(raw(HEADER + f'<row r="2"><c><v>1</v></c>{cell}</row>'))
    assert (error.code, locations(error)) == ("formulas_without_results", ["cell B2"])


def test_results_that_may_be_outdated_are_reported() -> None:
    rows = HEADER + '<row r="2"><c><f>1+1</f><v>0</v></c><c><v>1</v></c></row>'
    # calcPr follows the sheets in a real file, but openpyxl accepts any order.
    data = raw(rows, workbook='<calcPr fullCalcOnLoad="1"/>')
    assert warning(parse_workbook(data), "outdated_results").count == 1
    data = raw(HEADER + text_row(2, "1", "2"), workbook='<calcPr fullCalcOnLoad="1"/>')
    assert parse_workbook(data).warnings == ()
    for calculation in ("", '<calcPr calcId="191029"/>', '<calcPr fullCalcOnLoad="0"/>'):
        codes = {w.code for w in parse_workbook(raw(rows, workbook=calculation)).warnings}
        assert codes == {"formula_results"}


def test_empty_results_beside_and_below_the_table_are_ignored() -> None:
    empty = '<c t="str"><f>""</f><v></v></c>'
    rows = HEADER + f'<row r="2"><c><v>1</v></c><c/>{empty}</row><row r="3">{empty}</row>'
    parsed = parse_workbook(raw(rows))
    assert (cells_of(parsed), parsed.warnings) == ([("1", "")], ())


# Worksheets


def test_a_worksheet_must_be_chosen_if_several_are_visible() -> None:
    data = table(["a"], [1], Second=[["b"], [2]], Third=[["c"], [3]])
    error = rejected(data)
    assert isinstance(error, SheetRequiredError)
    assert [(i.location, i.message) for i in error.issues] == [
        ("sheet 1", "Sheet"),
        ("sheet 2", "Second"),
        ("sheet 3", "Third"),
    ]
    parsed = parse_workbook(data, 2)
    assert (parsed.names, parsed.sheet, parsed.sheet_name) == (("b",), 2, "Second")
    assert parsed.warnings == ()
    error = rejected(data, 4)
    assert (error.code, error.issues[0].message) == (
        "unknown_sheet",
        "The workbook has only 3 worksheets.",
    )


def test_every_worksheet_is_listed() -> None:
    more: dict[str, list[list[Any]]] = {f"s{i}": [["a"], [1]] for i in range(40)}
    data = table(["a"], [1], **more)
    assert len(rejected(data).issues) == 41


def test_hidden_worksheets() -> None:
    def build(workbook: Any) -> None:
        workbook.active.append(["secret"])
        workbook.active.append([1])
        workbook.active.sheet_state = "hidden"
        sheet = workbook.create_sheet("Shown")
        sheet.append(["a"])
        sheet.append([2])
        workbook.active = 1

    data = saved(build)
    parsed = parse_workbook(data)
    assert (parsed.sheet, parsed.names) == (2, ("a",))
    assert warning(parsed, "hidden_sheets").count == 1
    assert parse_workbook(data, 1).names == ("secret",)


def test_charts_do_not_count_as_worksheets() -> None:
    def build(workbook: Any) -> None:
        workbook.active.append(["a"])
        workbook.active.append([1])
        workbook.create_chartsheet("Chart", 0)

    parsed = parse_workbook(saved(build))
    assert (parsed.sheet, parsed.sheet_name) == (1, "Sheet")


# Layout


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (table(), "empty_file"),
        (table(["a", "b"]), "no_rows"),
        (raw(HEADER + '<row r="9"><c s="0"/></row>'), "no_rows"),
        (raw("", sheet_xml=f'<worksheet xmlns="{MAIN}"/>'), "empty_file"),
    ],
)
def test_empty_worksheets(data: bytes, code: str) -> None:
    assert rejected(data).code == code


def test_table_that_does_not_start_in_the_first_cell() -> None:
    def build(workbook: Any) -> None:
        for reference, value in {"C4": "x", "E4": "y", "C5": 1, "D5": 2, "C8": 3}.items():
            workbook.active[reference] = value

    parsed = parse_workbook(saved(build))
    assert parsed.names == ("x", "Unnamed column 2", "y")
    assert cells_of(parsed) == [("1", "2", ""), ("3", "", "")]
    assert warning(parsed, "unnamed_column").message.startswith("Column D has no name")
    blank = warning(parsed, "blank_rows_skipped")
    assert (blank.count, blank.lines) == (5, (1, 2, 3, 6, 7))


def test_index_column_without_a_name_is_kept() -> None:
    parsed = parse_workbook(table([None, "a"], [0, 5], [1, 6]))
    assert (parsed.names, parsed.columns[0]) == (("Unnamed column 1", "a"), ("0", "1"))


def test_blank_rows_count_as_missing_in_a_single_column() -> None:
    parsed = parse_workbook(table(["a"], [1], [None], [2]))
    assert parsed.columns == (("1", "", "2"),)
    assert warning(parsed, "blank_rows_as_missing").lines == (3,)


def test_a_huge_gap_is_counted_and_not_stored() -> None:
    parsed = parse_workbook(raw(HEADER + text_row(1_048_576, "1", "2")))
    assert warning(parsed, "blank_rows_skipped").count == 1_048_574
    error = rejected(raw(text_row(1, "a") + text_row(1_048_576, "1")), limits=Limits(max_cells=9))
    assert error.code == "too_many_cells"


def test_values_beside_the_table_are_refused() -> None:
    error = rejected(table(["Report 2026"], [], ["a", "b", "c"], [1, 2, 3]))
    assert (error.code, error.total) == ("unnamed_values", 2)
    assert locations(error) == ["cell B3", "cell B4"]
    assert "row 1" in error.issues[0].message


def test_duplicate_names_are_refused() -> None:
    error = rejected(table([None, "a", "b", "a"], [None, 1, 2, 3]))
    assert (error.code, locations(error)) == ("duplicate_columns", ["row 1"])
    assert "Columns B, D have the same name" in error.issues[0].message


def test_merged_cells_are_not_filled_in() -> None:
    def build(workbook: Any) -> None:
        for row in (["group", "n"], ["x", 1], [None, 2], ["y", 3]):
            workbook.active.append(row)
        for reference in ("B4:C4", "A2:A3", "A50:B50"):
            workbook.active.merge_cells(reference)

    parsed = parse_workbook(saved(build))
    assert parsed.columns[0] == ("x", "", "y")
    merged = warning(parsed, "merged_cells")
    assert (merged.count, merged.lines) == (2, (2, 4))


def test_hidden_rows_are_included_and_reported() -> None:
    def build(workbook: Any) -> None:
        for row in (["a"], [1], [2]):
            workbook.active.append(row)
        workbook.active.row_dimensions[3].hidden = True

    parsed = parse_workbook(saved(build))
    assert parsed.columns == (("1", "2"),)
    assert warning(parsed, "hidden_rows").lines == (3,)


# Limits


@pytest.mark.parametrize(
    ("limits", "code"),
    [
        (Limits(max_bytes=100), "too_large"),
        (Limits(max_expanded_bytes=1000), "workbook_too_large"),
        (Limits(max_cells=3), "too_many_cells"),
        (Limits(max_columns=1), "too_many_columns"),
    ],
)
def test_limits(limits: Limits, code: str) -> None:
    data = table(["a", "b"], [1, 2], [3, 4])
    assert rejected(data, limits=limits).code == code


def test_default_expanded_limit_stops_a_bomb_before_it_is_read() -> None:
    data = raw(HEADER, extra={"xl/media/image.bin": bytes(200_000_000)})
    assert len(data) < 1_000_000
    assert rejected(data).code == "workbook_too_large"


def test_false_sizes_do_not_help(monkeypatch: pytest.MonkeyPatch) -> None:
    data = bytearray(raw(HEADER + text_row(2, "1", "2") * 1))
    # The central directory states each size a second time. State 1 byte for the worksheet.
    entry = data.rindex(b"xl/worksheets/sheet1.xml") - 46
    assert data[entry : entry + 4] == b"PK\x01\x02"
    data[entry + 24 : entry + 28] = (1).to_bytes(4, "little")
    assert rejected(bytes(data)).code == "malformed_workbook"


def test_large_structure_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(excel, "MAX_PART_BYTES", 100)
    assert rejected(table(["a"], [1])).code == "workbook_too_large"


# Damage and attacks


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"", "empty_file"),
        (b"a,b\n1,2\n", "not_a_workbook"),
        (packed({"word/document.xml": b"<a/>"}), "not_a_workbook"),
        (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + bytes(600), "unsupported_workbook"),
        (raw(HEADER, extra={"xl/vbaProject.bin": b"x"}), "unsupported_workbook"),
        (raw(HEADER, extra={"xl/workbook.bin": b"x"}), "unsupported_workbook"),
        (
            raw(HEADER, extra={"xl/workbook.xml": b'<w xmlns="http://purl.oclc.org/ooxml/x"/>'}),
            "unsupported_workbook",
        ),
        (packed({"[Content_Types].xml": b"<a/>"}, zipfile.ZIP_LZMA), "unsupported_workbook"),
        (b"PK\x03\x04 cut off", "malformed_workbook"),
        (table(["a"], [1])[:-30], "malformed_workbook"),
        (packed({"[Content_Types].xml": b"<Types>"}), "malformed_workbook"),
        (raw(HEADER, extra={"xl/workbook.xml": b"<a/>"}), "empty_file"),
    ],
)
def test_other_files(data: bytes, code: str) -> None:
    assert rejected(data).code == code


@pytest.mark.parametrize(
    "rows",
    [
        '<row r="2"><c t="s"><v>5</v></c></row>',
        '<row r="2"><c t="s"><v>-1</v></c></row>',
        '<row r="2"><c t="zzz"><v>5</v></c></row>',
        '<row r="2"><c t="b"><v>5</v></c></row>',
        '<row r="2"><c s="99"><v>5</v></c></row>',
        '<row r="2"><c s="-1"><v>5</v></c></row>',
        '<row r="2"><c r="B2"/><c r="A2"/></row>',
        '<row r="2"><c r="A2"/><c r="A2"/></row>',
        '<row r="2"><c r="A3"/></row>',
        '<row r="2"><c r="A"/></row>',
        '<row r="2"><c r="2"/></row>',
        '<row r="2"><c r="ZZZZ2"/></row>',
        '<row r="1"/>',
        '<row r="-5"/>',
        '<row r="x"/>',
        '<row r="1048577"/>',
        '<row r="2"><c>',
    ],
)
def test_damaged_worksheets(rows: str) -> None:
    assert rejected(raw(HEADER + rows)).code == "malformed_workbook"


@pytest.mark.parametrize(
    "part", ["xl/worksheets/sheet1.xml", "xl/sharedStrings.xml", "xl/workbook.xml"]
)
@pytest.mark.parametrize(
    "declaration",
    [
        '<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;">',
        '<!ENTITY a SYSTEM "file:///etc/passwd">',
    ],
)
def test_entities_are_never_expanded(part: str, declaration: str) -> None:
    attack = f'<!DOCTYPE x [{declaration}]><x xmlns="{MAIN}">&a;</x>'
    assert rejected(raw(HEADER, extra={part: attack.encode()})).code == "malformed_workbook"


def test_missing_worksheet_is_not_skipped() -> None:
    with zipfile.ZipFile(io.BytesIO(raw(HEADER))) as archive:
        parts = {n: archive.read(n) for n in archive.namelist() if "sheet1" not in n}
    assert rejected(packed(parts)).code == "malformed_workbook"


def test_damage_message_does_not_repeat_cells() -> None:
    error = rejected(raw(HEADER + '<row r="2"><c><v>private</v></c></row>'))
    assert "private" not in "".join(issue.message for issue in error.issues)


_VALID = raw(
    text_row(1, "a", "b")
    + '<row r="2"><c r="A2" s="1"><v>46053</v></c><c t="s"><v>0</v></c></row>',
    strings="<si><t>x</t></si>",
    formats=("yyyy-mm-dd",),
)
_PARTS = {
    n: zipfile.ZipFile(io.BytesIO(_VALID)).read(n)
    for n in zipfile.ZipFile(io.BytesIO(_VALID)).namelist()
}


@pytest.mark.filterwarnings("ignore::UserWarning")
@settings(max_examples=300, deadline=None)
@given(
    st.sampled_from(sorted(_PARTS)),
    st.integers(0, 2000),
    st.integers(0, 12),
    st.sampled_from([b"", b"0", b"-1", b"<", b'"', b"<a/>", b"\xff", b"sheet", b"99999999999"]),
)
def test_damage_anywhere_is_either_harmless_or_explained(
    part: str, start: int, length: int, replacement: bytes
) -> None:
    content = _PARTS[part]
    start %= len(content)
    damaged = content[:start] + replacement + content[start + length :]
    try:
        parsed = parse_workbook(packed(_PARTS | {part: damaged}))
    except DatasetError:
        return
    assert parsed.row_count >= 1


@settings(max_examples=100, deadline=None)
@given(
    st.lists(
        st.lists(
            st.none()
            | st.integers(-(10**15), 10**15)
            | st.floats(allow_nan=False, allow_infinity=False)
            | st.text(st.characters(categories=("L", "N", "P", "Zs")), min_size=1, max_size=9),
            min_size=2,
            max_size=2,
        ),
        min_size=1,
        max_size=8,
    )
)
def test_values_survive_a_round_trip(rows: list[list[Any]]) -> None:
    # Text that starts with = would be saved as a formula, and _x as a code.
    rows = [[f"t{v}" if isinstance(v, str) else v for v in row] for row in rows]
    rows = [row for row in rows if row != [None, None]] or [[1, 2]]
    found = cells_of(parse_workbook(table(["a", "b"], *rows)))
    for expected, actual in zip(rows, found, strict=True):
        for value, text in zip(expected, actual, strict=True):
            if value is None:
                assert text == ""
            elif isinstance(value, str):
                assert text == value
            else:
                # openpyxl saves at most 16 digits.
                assert float(text) == float(f"{value:.16g}")
