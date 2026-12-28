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


def test_vercel_routes_use_only_generated_data(tmp_path, monkeypatch):
    from api import index
    from concurrent.futures import ThreadPoolExecutor

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(index, "_store", None)
    with ThreadPoolExecutor(max_workers=3) as pool:
        paths = list(pool.map(lambda _: index.demo_path(), range(3)))
    assert len(set(paths)) == 1
    with index._store[0], TestClient(index.app) as client:
        data = client.get("/api/overview").json()
        assert data["demo"] and data["stages"][0] == 480
        assert client.get("/api/index?endpoint=overview").json() == data
        assert client.post("/api/index?endpoint=count", json=data["study"]).json() == {
            "count": data["stages"][-1]
        }
        assert (
            client.post(
                "/api/index?endpoint=compare",
                json={"left": data["study"], "right": {**data["study"], "age": 40}},
            ).status_code
            == 200
        )
        assert all(client.post("/api/index?endpoint=checks").json().values())
        assert client.get("/api/index?endpoint=private").status_code == 404
        assert not (tmp_path / "data").exists()


def test_no_demo_fallback_when_local_store_missing(tmp_path):
    c = TestClient(create_app(tmp_path / "missing.duckdb"))
    assert c.get("/api/overview").status_code == 503
