"""API 端到端测试（mocked GLM）。"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(mock_glm):
    from app.main import create_app
    return TestClient(create_app())


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"ok": True, "service": "python"}


def test_run_text_summary_success(client, mock_glm):
    mock_glm.set_response("这是摘要")
    r = client.post("/v1/capabilities/run", json={
        "capability": "text_summary",
        "input": {"text": "abc" * 100, "max_length": 50},
        "request_id": "req-1",
    })
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["ok"] is True
    assert j["data"]["result"] == "这是摘要"
    assert j["meta"]["request_id"] == "req-1"
    assert j["meta"]["capability"] == "text_summary"
    assert j["meta"]["elapsed_ms"] >= 0


def test_run_capability_not_found(client, mock_glm):
    r = client.post("/v1/capabilities/run", json={
        "capability": "ghost", "input": {},
    })
    assert r.status_code == 200
    j = r.json()
    assert j["ok"] is False
    assert j["error"]["code"] == "CAPABILITY_NOT_FOUND"


def test_run_invalid_input(client, mock_glm):
    r = client.post("/v1/capabilities/run", json={
        "capability": "text_summary",
        "input": {"max_length": 30},  # missing text
    })
    j = r.json()
    assert j["ok"] is False
    assert j["error"]["code"] == "INVALID_INPUT"
    assert j["error"]["details"]["field"] == "text"


def test_list_capabilities(client):
    r = client.get("/v1/capabilities")
    j = r.json()
    assert j["ok"]
    names = {c["name"] for c in j["data"]["capabilities"]}
    assert {"text_summary", "translate"}.issubset(names)


def test_skills_install_requires_xor(client):
    r = client.post("/v1/skills/install", json={"github_url": "x", "prompt": "y"})
    assert r.status_code == 422  # pydantic validation


def test_skills_list_empty(client):
    r = client.get("/v1/skills")
    j = r.json()
    assert j["ok"] and j["data"]["count"] == 0
