import duckdb
import pytest
from fastapi.testclient import TestClient
from backend.pipeline import build
from backend.api import create_app, STUDY, count


def test_combination_and_ingredient_queries(source):
    with (source / "medications.csv").open("a") as f:
        for i in range(12):
            f.write(f"fake{i},2019-02-02,1656354,Combination\n")
    db = source / "test.duckdb"
    build(source, db)
    client = TestClient(create_app(db))
    options = client.get("/api/overview").json()["drugs"]
    for name in ("valsartan", "sacubitril", "sacubitril / valsartan"):
        assert name in options
        assert client.post("/api/count", json={"drug": name}).json() == {"count": 12}


@pytest.mark.parametrize("code", ["", "unknown"])
def test_description_fallback(source, code):
    path = source / "medications.csv"
    path.write_text(
        path.read_text().replace(
            "860975,Metformin", code + ",24 HR METFORMIN 500mg Oral Tablet"
        )
    )
    db = source / "test.duckdb"
    build(source, db)
    with duckdb.connect(str(db), read_only=True) as c:
        assert count(c, STUDY) == 10
        assert c.execute("select count(code) from medications").fetchone() == (0,)
        assert c.execute(
            "select affected from changes where rule='Matched from description'"
        ).fetchone() == (15,)


def test_unrecognized_drug_is_logged(source):
    with (source / "medications.csv").open("a") as f:
        f.write("fake1,2019-02-02,000,NotMetformin\n")
    db = source / "test.duckdb"
    build(source, db)
    with duckdb.connect(str(db), read_only=True) as c:
        assert c.execute(
            "select count(*) from rejections where reason='Unknown drug'"
        ).fetchone() == (1,)
