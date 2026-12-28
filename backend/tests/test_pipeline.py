import duckdb
from backend.pipeline import build


def test_invalid_inputs_have_traceable_reasons(db):
    with duckdb.connect(str(db), read_only=True) as c:
        rows = c.execute(
            "select source_file,source_row,reason from rejections"
        ).fetchall()
        assert len(rows) == len(set(rows)) == 7
        assert {r[2] for r in rows} == {
            "Invalid birth date",
            "Duplicate patient",
            "Unknown patient",
            "Invalid event date",
            "Incompatible unit",
            "Duplicate event",
            "Invalid numeric value",
        }
        assert c.execute(
            "select result,unit from observations where code='10834-0'"
        ).fetchall() == [(20.0, "g/L")]


def test_private_stable_store(db, source):
    def read():
        with duckdb.connect(str(db), read_only=True) as c:
            assert c.execute("select count(*) from patients").fetchone() == (14,)
            return c.execute("select * from patients order by pid").fetchall()

    first = read()
    assert all(
        len(pid) == 32 and born.isoformat() != "2000-01-01" for pid, born, _ in first
    )
    assert b"TestName" not in db.read_bytes() and b"fake0" not in db.read_bytes()
    build(source, db)
    assert first == read()
