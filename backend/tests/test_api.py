import json

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(monkeypatch_module=None):
    import os
    os.environ["CODEMATE_PROVIDER"] = "mock"
    from app.main import create_app
    from app import store
    store._conn = None  # 重置 sqlite 连接，避免测试间干扰
    return TestClient(create_app())


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    d = r.json()
    assert d["status"] == "ok" and "python" in d["languages"]


def test_generate_sync(client):
    r = client.post("/api/generate", json={
        "description": "写一个排序函数", "language": "python", "stream": False})
    assert r.status_code == 200
    assert "def " in r.json()["code"]


def test_generate_sse(client):
    with client.stream("POST", "/api/generate",
                       json={"description": "排序", "stream": True}) as r:
        assert r.status_code == 200
        events = []
        for line in r.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))
    assert any("delta" in e for e in events)
    assert events[-1].get("done") is True
    assert "history_id" in events[-1]


def test_complete(client):
    r = client.post("/api/complete", json={
        "prefix": "def calc(a, b):\n    ", "suffix": "", "language": "python"})
    assert r.status_code == 200 and "completion" in r.json()


def test_review_testgen_docgen_fix(client):
    code = "def add(a, b):\n    return a + b\n"
    assert client.post("/api/review", json={"code": code}).status_code == 200
    d = client.post("/api/testgen", json={"code": code}).json()
    assert d["passed"] is True
    assert client.post("/api/docgen", json={"code": code}).json()["markdown"]
    f = client.post("/api/fix", json={"code": code, "error": "TypeError: bad"}).json()
    assert "fixed_code" in f


def test_index_and_history(client):
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as td:
        (Path(td) / "x.py").write_text("def ax():\n    pass\n", encoding="utf-8")
        r = client.post("/api/project/index", json={"path": td})
    assert r.status_code == 200 and r.json()["chunks"] >= 1
    hist = client.get("/api/history?limit=10").json()["items"]
    assert hist  # 前面的调用已入库


def test_explain(client):
    r = client.post("/api/explain", json={"code": "print(1)", "language": "python"})
    assert r.status_code == 200 and r.json()["answer"]
