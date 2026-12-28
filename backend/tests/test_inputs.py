import duckdb
import pytest
from backend.pipeline import build


def test_trim_before_conversion_and_matching(source):
    f = source / "observations.csv"
    f.write_text(
        f.read_text().replace(
            "fake13,2018-02-01,10834-0,2,g/dL",
            " fake13 , 2018-02-01 , 10834-0 , 2 , g/dL ",
        )
    )
    db = source / "test.duckdb"
    build(source, db)
    with duckdb.connect(str(db), read_only=True) as c:
        assert c.execute(
            "select result,unit from observations where code='10834-0'"
        ).fetchall() == [(20, "g/L")]


def test_separate_encounters_survive_normalization(source):
    f = source / "observations.csv"
    f.write_text(
        "PATIENT,DATE,CODE,VALUE,UNITS,TYPE,ENCOUNTER\n"
        + "".join(
            f"fake1,2018-01-02,4548-4,6,%,numeric,{x}\n" for x in ["A", "A ", "B"]
        )
    )
    db = source / "test.duckdb"
    build(source, db)
    with duckdb.connect(str(db), read_only=True) as c:
        assert c.execute(
            "select occurrence from observations order by 1"
        ).fetchall() == [(1,), (2,)]
        assert c.execute(
            "select affected from changes where source_file='observations' and rule='Separate events retained'"
        ).fetchone() == (1,)
        assert c.execute(
            "select count(*) from rejections where reason='Duplicate event'"
        ).fetchone() == (1,)


@pytest.mark.parametrize(
    "content",
    [
        "",
        "BAD,HEADER\n1,2\n",
        "PATIENT,DATE,CODE,VALUE,UNITS,CODE\n",
        "PATIENT,DATE,CODE,VALUE,UNITS\nfake1,2018-01-01",
    ],
)
def test_bad_structure_does_not_replace_store(source, db, content):
    before = db.read_bytes()
    (source / "observations.csv").write_text(content)
    with pytest.raises((ValueError, duckdb.Error)):
        build(source, db)
    assert db.read_bytes() == before


def test_header_only_table(source):
    (source / "observations.csv").write_text("PATIENT,DATE,CODE,VALUE,UNITS\n")
    db = source / "test.duckdb"
    build(source, db)
    with duckdb.connect(str(db), read_only=True) as c:
        assert c.execute("select count(*) from observations").fetchone() == (0,)
