from fastapi.testclient import TestClient
from backend.api import create_app, STUDY
from backend.pipeline import build


def test_protect_nine_accept_ten(source):
    f = source / "observations.csv"
    f.write_text(
        f.read_text().replace(
            "fake10,2018-01-02,4548-4,6", "fake10,2018-01-02,4548-4,5"
        )
    )
    db = source / "test.duckdb"
    build(source, db)
    client = TestClient(create_app(db))
    assert client.post("/api/count", json=STUDY.model_dump()).status_code == 403
    assert client.get("/api/overview").json()["stages"][-1] is None
    assert client.post(
        "/api/count", json={**STUDY.model_dump(), "threshold": 5.6}
    ).json() == {"count": 10}


def test_small_difference_blocks_both_counts(db):
    c = TestClient(create_app(db))
    r = c.post("/api/compare", json={"left": {}, "right": STUDY.model_dump()})
    assert r.status_code == 403
    assert set(r.json()) == {"detail"}


def test_identical_safe_cohorts(db):
    c = TestClient(create_app(db))
    assert c.post("/api/compare", json={"left": {}, "right": {}}).json() == {
        "left": 14,
        "right": 14,
    }


def test_comparison_rejects_individual_filters(db):
    c = TestClient(create_app(db))
    r = c.post("/api/compare", json={"left": {"pid": "fake0"}, "right": {}})
    assert r.status_code == 422 and "fake0" not in r.text


def test_safe_subset(source):
    with (source / "patients.csv").open("a") as f:
        for i in range(12):
            f.write(f"other{i},1990-01-01,Sample\n")
    db = source / "temp.duckdb"
    build(source, db)
    r = TestClient(create_app(db)).post(
        "/api/compare", json={"left": {}, "right": STUDY.model_dump()}
    )
    assert r.json() == {"left": 26, "right": 10}
