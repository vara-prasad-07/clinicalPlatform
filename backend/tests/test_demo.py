from backend.demo import build_demo
from backend.api import STUDY, create_app
from fastapi.testclient import TestClient


def test_generated_demo_is_isolated_and_queryable(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    local = tmp_path / "data" / "clinical.duckdb"
    local.parent.mkdir()
    local.write_bytes(b"untouched")
    workspace, db = build_demo()
    with workspace:
        assert not list(db.parent.glob("**/*.csv"))
        client = TestClient(create_app(db))
        overview = client.get("/api/overview").json()
        assert overview["stages"][0] == 480
        assert overview["stages"][-1] >= 10
        query = STUDY.model_dump()
        result = client.post(
            "/api/compare", json={"left": query, "right": {**query, "age": 40}}
        )
        assert result.status_code == 200
        assert result.json()["left"] > result.json()["right"] >= 10
        assert (
            client.post("/api/count", json={**query, "threshold": 99}).status_code
            == 403
        )
        assert all(client.post("/api/checks").json().values())
    assert local.read_bytes() == b"untouched"
    assert not db.exists()
