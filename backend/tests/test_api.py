import duckdb
from fastapi.testclient import TestClient
from backend.api import create_app, STUDY, count
from backend.pipeline import build


def test_study_and_shift_invariance(db, source):
    client = TestClient(create_app(db))
    result = client.get("/api/overview").json()
    assert result["stages"] == [14, 14, 14, 13, 10]
    assert client.post("/api/count", json=STUDY.model_dump()).json() == {"count": 10}
    build(source, db, shift=False)
    with duckdb.connect(str(db), read_only=True) as c:
        assert count(c, STUDY) == 10


def test_filters_and_suppression(db):
    client = TestClient(create_app(db))
    for query, n in [
        ({"drug": "metformin"}, 14),
        ({"diagnosis": "44054006"}, 14),
        ({"lab": "4548-4", "threshold": 5.7}, 12),
    ]:
        assert client.post("/api/count", json=query).json() == {"count": n}
    for value in [7, 100]:
        r = client.post("/api/count", json={"lab": "4548-4", "threshold": value})
        assert r.status_code == 403 and "count" not in r.json()
    for invalid in [
        {"patient": "fake1"},
        {"age": 18},
        {"lab": "4548-4"},
        {"diagnosis": "1' OR true"},
    ]:
        r = client.post("/api/count", json=invalid)
        assert r.status_code == 422 and "fake1" not in r.text
    assert "fake1" not in client.get("/api/overview").text


def test_missing_store(tmp_path):
    assert (
        TestClient(create_app(tmp_path / "absent")).get("/api/overview").status_code
        == 503
    )


def test_interactive_checks_do_not_touch_study(db):
    client = TestClient(create_app(db))
    checks = client.post("/api/checks").json()
    assert len(checks) == 5 and all(checks.values())
    assert client.post("/api/count", json=STUDY.model_dump()).json() == {"count": 10}
