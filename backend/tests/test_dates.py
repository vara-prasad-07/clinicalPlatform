import duckdb
import pytest
from backend.api import STUDY, count
from backend.pipeline import build


@pytest.mark.parametrize("stop", ["2016-01-01", "2018-02-30", "bad-date"])
def test_invalid_stop_keeps_first_underage_start(source, stop):
    path = source / "medications.csv"
    rows = path.read_text().splitlines()
    rows[0] += ",STOP"
    for i in range(1, len(rows)):
        rows[i] += "," + (stop if i == len(rows) - 1 else "")
    path.write_text("\n".join(rows) + "\n")
    db = source / "check.duckdb"
    build(source, db)
    with duckdb.connect(str(db), read_only=True) as c:
        assert count(c, STUDY) == 10
        assert c.execute(
            "select end_day from medications where age_at_start=17"
        ).fetchall() == [(None,)]
        assert c.execute(
            "select source_file,source_row,reason from corrections"
        ).fetchall() == [("medications", len(rows) - 1, "Invalid stop cleared")]
