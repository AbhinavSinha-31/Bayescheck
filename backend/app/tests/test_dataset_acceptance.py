"""The same data as CSV, TSV and XLSX, from upload to deletion, compared with pandas."""

import io
import math
import random
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.tests.test_dataset_api import URL, assert_nothing_stored, upload
from app.tests.workbooks import table

_random = random.Random(2026)  # noqa: S311
HEADER = ["id", "score", "arm", "visit", "responded"]
ROWS: list[list[Any]] = [
    [
        f"{i:04}",
        None if i % 17 == 0 else round(_random.gauss(50, 12), 3),
        _random.choice(["control", "low dose", "high dose"]),
        date(2026, 1, 1) + timedelta(days=_random.randrange(200)),
        _random.random() < 0.4,
    ]
    for i in range(1, 501)
]


def delimited(separator: str) -> bytes:
    lines = [HEADER, *(["" if cell is None else str(cell) for cell in row] for row in ROWS)]
    return "\n".join(separator.join(line) for line in lines).encode()


CSV, TSV, XLSX = delimited(","), delimited("\t"), table(HEADER, *ROWS)


def read_with_pandas(name: str) -> pd.DataFrame:
    if name.endswith(".xlsx"):
        return pd.read_excel(io.BytesIO(XLSX), dtype={"id": str}, parse_dates=["visit"])
    data, separator = (CSV, ",") if name.endswith(".csv") else (TSV, "\t")
    return pd.read_csv(io.BytesIO(data), sep=separator, dtype={"id": str}, parse_dates=["visit"])


@pytest.mark.parametrize(("name", "data"), [("a.csv", CSV), ("a.tsv", TSV), ("a.xlsx", XLSX)])
def test_upload_preview_profile_and_delete(
    client: TestClient, tmp_path: Path, name: str, data: bytes
) -> None:
    response = upload(client, data, name)
    assert response.status_code == 201
    path = f"{URL}/{response.json()['id']}"
    assert (tmp_path / "datasets" / response.json()["id"] / "original").read_bytes() == data

    rows = client.get(f"{path}/preview", params={"limit": 500}).json()["rows"]
    for row, original in zip(rows, ROWS, strict=True):
        expected = ["" if cell is None else str(cell) for cell in original]
        if name.endswith(".xlsx"):
            expected[4] = expected[4].upper()
            assert float(row["cells"][1] or "nan") == pytest.approx(
                math.nan if original[1] is None else original[1], abs=0, nan_ok=True
            )
            row["cells"][1] = expected[1]
        assert row["cells"] == expected

    frame = read_with_pandas(name)
    profile = client.get(f"{path}/profile").json()
    identifier, score, arm, visit, responded = profile["columns"]
    assert profile["rows"] == len(frame)
    assert [c["missing"] for c in profile["columns"]] == frame.isna().sum().tolist()
    assert [c["distinct"] for c in profile["columns"]] == frame.nunique().tolist()

    assert (identifier["kind"], identifier["numeric"]) == ("text", None)
    values = frame["score"]
    assert score["numeric"] == pytest.approx(
        {
            "mean": values.mean(),
            "std": values.std(),
            "min": values.min(),
            "q1": values.quantile(0.25),
            "median": values.median(),
            "q3": values.quantile(0.75),
            "max": values.max(),
            "skewness": values.skew(),
            "kurtosis": values.kurt(),
            "zeros": int((values == 0).sum()),
            "negatives": int((values < 0).sum()),
        },
        rel=1e-12,
    )
    top = {entry["value"]: entry["count"] for entry in arm["categorical"]["top"]}
    assert top == frame["arm"].value_counts().to_dict()
    assert visit["datetime"]["earliest"] == str(frame["visit"].min().date())
    assert visit["datetime"]["latest"] == str(frame["visit"].max().date())
    span = frame["visit"].max() - frame["visit"].min()
    assert visit["datetime"]["range_seconds"] == span.total_seconds()
    assert responded["boolean"]["true_count"] == int(frame["responded"].sum())

    assert client.delete(path).status_code == 204
    assert_nothing_stored(client, tmp_path)
