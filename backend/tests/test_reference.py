"""Optional independent check of the official synthetic CSVs against the local build."""

import csv
import os
from datetime import date
from pathlib import Path

import duckdb
import pytest

from backend.api import STUDY, count
from backend.pipeline import DB, FILES


@pytest.mark.skipif(
    not os.getenv("COHERENT_DIR"),
    reason="Set COHERENT_DIR after building the official dataset",
)
def test_reference_csv_count():
    folder = Path(os.environ["COHERENT_DIR"])
    totals = {}

    def rows(name):
        with (folder / f"{name}.csv").open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            totals[name] = 0
            for row in reader:
                totals[name] += 1
                yield row

    born = {r["Id"]: date.fromisoformat(r["BIRTHDATE"]) for r in rows("patients")}
    diagnosed = {r["PATIENT"] for r in rows("conditions") if r["CODE"] == "44054006"}
    first = {}
    for row in rows("medications"):
        if "metformin" in row["DESCRIPTION"].lower():
            person = row["PATIENT"]
            first[person] = min(
                first.get(person, date.max), date.fromisoformat(row["START"][:10])
            )

    adults = set()
    for person in diagnosed.intersection(first):
        start, birth = first[person], born[person]
        birthday_pending = (start.month, start.day) < (birth.month, birth.day)
        if start.year - birth.year - birthday_pending >= 18:
            adults.add(person)

    matches = set()
    for row in rows("observations"):
        person = row["PATIENT"]
        if (
            person in adults
            and row["CODE"] == "4548-4"
            and row["UNITS"] == "%"
            and date.fromisoformat(row["DATE"][:10]) > first[person]
            and float(row["VALUE"]) > 5.7
        ):
            matches.add(person)

    with duckdb.connect(str(DB), read_only=True) as c:
        actual = count(c, STUDY)
        if actual != len(matches):
            pytest.fail("Study result differs from the raw-file reference")
        for name in FILES:
            kept = c.execute(f"select count(*) from {name}").fetchone()[0]
            removed = c.execute(
                "select count(*) from rejections where source_file=?", [name]
            ).fetchone()[0]
            assert kept + removed == totals[name]
