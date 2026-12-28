from datetime import date

import duckdb
import pytest
from backend.pipeline import FILES, build


def test_every_row_accounted_for_and_shift_shared(db, source):
    with duckdb.connect(str(db), read_only=True) as c:
        for table in FILES:
            total = len((source / f"{table}.csv").read_text().splitlines()) - 1
            kept = c.execute(f"select count(*) from {table}").fetchone()[0]
            removed = c.execute(
                "select count(distinct source_row) from rejections where source_file=?",
                [table],
            ).fetchone()[0]
            assert kept + removed == total
        # One fixture prescription crosses midnight in UTC. Preserve written days.
        dates = c.execute("""
            select born, d.event_day, m.event_day, o.event_day
            from patients p join conditions d using(pid)
            join medications m using(pid) join observations o using(pid)
            where m.age_at_start=18 and o.result=6
        """).fetchall()
        assert dates
        raw = [date(2000, 1, 1), date(2023, 1, 1), date(2018, 1, 1), date(2018, 1, 2)]
        for shifted in dates:
            offsets = {(after - before).days for after, before in zip(shifted, raw)}
            assert len(offsets) == 1 and 0 < abs(offsets.pop()) <= 180


def test_rebuild_failure_keeps_last_good_store(source, db):
    previous = db.read_bytes()
    (source / "observations.csv").unlink()
    with pytest.raises(duckdb.IOException):
        build(source, db)
    assert db.read_bytes() == previous


def test_blank_fields_and_new_patients(source, db):
    with (source / "patients.csv").open("a") as f:
        f.write("new,1990-01-01,\nmissing,,\n")
    with (source / "observations.csv").open("a") as f:
        f.write("new,2022-01-02,4548-4,6,,numeric\n")
    build(source, db)
    with duckdb.connect(str(db), read_only=True) as c:
        assert c.execute("select count(*) from patients").fetchone() == (15,)
        assert c.execute(
            "select count(*) from rejections where reason='Missing unit'"
        ).fetchone() == (1,)
        assert c.execute(
            "select count(*) from rejections where reason='Invalid birth date'"
        ).fetchone() == (2,)
