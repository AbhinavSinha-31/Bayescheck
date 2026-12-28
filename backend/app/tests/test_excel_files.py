"""Workbooks saved by Microsoft Excel 2024 for Windows (version 16.0, build 20729).

``cells.json`` holds what Excel itself reported for each cell (its ``Value2`` property), as row,
column, type and value. The other tests build workbooks with openpyxl or by hand, which cannot show
how Excel really writes them.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from app.datasets.excel import SheetRequiredError, parse_workbook
from app.datasets.inference import infer_types
from app.datasets.models import DatasetError, RawTable

FILES = Path(__file__).parent / "excel_files"
CELLS = json.loads((FILES / "cells.json").read_text(encoding="utf-8"))


def read(name: str, sheet: int | None = None) -> RawTable:
    return parse_workbook((FILES / name).read_bytes(), sheet)


def notes(table: RawTable) -> dict[tuple[str, str | None], int]:
    return {(w.code, w.column): w.count for w in table.warnings}


def as_days(text: str) -> float:
    """Turn a date, a time of day or a duration back into the number Excel stores."""
    if "-" in text:
        return (datetime.fromisoformat(text) - datetime(1899, 12, 30)) / timedelta(days=1)
    hours, minutes, seconds = text.split(":")
    return (int(hours) * 3600 + int(minutes) * 60 + float(seconds)) / 86_400


@pytest.mark.parametrize("source", CELLS)
def test_every_cell_matches_excel(source: str) -> None:
    name, sheet = source.split("#")
    table = read(name, int(sheet))
    expected = {(row, column): (kind, value) for row, column, kind, value in CELLS[source]}
    header, first = min(expected)
    for x, (title, column) in enumerate(zip(table.names, table.columns, strict=True), first):
        assert expected.pop((header, x)) == ("String", title)
        for y, text in enumerate(column, header + 1):
            kind, value = expected.pop((y, x), ("String", ""))
            if kind != "Double":
                assert text == (value.upper() if kind == "Boolean" else value)
            elif ":" in text or text[4:5] == "-":
                # Excel stores seconds as fractions of a day, so the last digits differ.
                assert as_days(text) == pytest.approx(float(value), abs=1e-8)
            else:
                assert float(text) == float(value)
    assert not expected, "Excel has values that were not read"


def test_types_and_warnings() -> None:
    table = read("values.xlsx")
    kinds = {column.name: column.kind for column in infer_types(table)}
    assert kinds == {
        "id": "text",
        "amount": "numeric",
        "price": "numeric",
        "share": "numeric",
        "padded": "numeric",
        "day": "datetime",
        "moment": "datetime",
        "clock": "text",
        "length": "text",
        "flag": "boolean",
        "text": "text",
        "formula": "numeric",
        "textformula": "categorical",
        "err": "text",
    }
    assert notes(table) == {
        ("percentages", "share"): 7,
        ("padded_numbers", "padded"): 7,
        ("formula_results", "formula"): 7,
        ("formula_results", "textformula"): 7,
        ("formula_results", "err"): 2,
        ("error_values", "err"): 2,
    }


def test_shared_array_and_spilled_formulas() -> None:
    # Excel stores an array formula only in its first cell. The others look like plain values.
    assert notes(read("formulas.xlsx")) == {
        ("formula_results", "shared"): 5,
        ("formula_results", "array"): 1,
        ("formula_results", "spill"): 1,
    }


def test_worksheets_and_layout() -> None:
    with pytest.raises(SheetRequiredError) as caught:
        read("layout.xlsx")
    # The chart sheet that comes first is not listed.
    assert [issue.message for issue in caught.value.issues] == [
        "Merged",
        "Filtered table",
        "Empty",
        "Secret (hidden)",
        "Very secret (hidden)",
    ]
    assert notes(read("layout.xlsx", 1)) == {("merged_cells", None): 2}
    assert notes(read("layout.xlsx", 2)) == {
        ("hidden_rows", None): 5,
        ("blank_rows_skipped", None): 2,
        ("formula_results", "half"): 10,
    }
    assert read("layout.xlsx", 5).names == ("v",)


def test_date_systems() -> None:
    # 60 is the 29th of February 1900, a day that exists only in Excel.
    assert read("early.xlsx").columns == (
        ("1900-01-01", "1900-02-28", "60", "1900-03-01", "9999-12-31"),
    )
    assert read("mac1904.xlsx").columns == (("2026-01-01", "12:00:00"),)


@pytest.mark.parametrize(
    ("name", "word"),
    [("strict.xlsx", "Strict"), ("binary.xlsb", ".xlsb"), ("password.xlsx", "password")],
)
def test_other_formats_are_refused(name: str, word: str) -> None:
    with pytest.raises(DatasetError) as caught:
        read(name)
    assert caught.value.code == "unsupported_workbook"
    assert word in caught.value.issues[0].message
