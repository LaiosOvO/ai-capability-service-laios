"""响应封装契约测试。"""
from __future__ import annotations

from app.core.envelope import fail, gen_request_id, success


def test_success_envelope_shape():
    env = success({"result": "hi"}, request_id="r1", capability="text_summary", elapsed_ms=12)
    assert env["ok"] is True
    assert env["data"] == {"result": "hi"}
    assert env["meta"]["request_id"] == "r1"
    assert env["meta"]["capability"] == "text_summary"
    assert env["meta"]["elapsed_ms"] == 12
    assert "error" not in env


def test_fail_envelope_shape():
    env = fail("INVALID_INPUT", "x 必填", "r1", "translate", 5, {"field": "x"})
    assert env["ok"] is False
    assert env["error"]["code"] == "INVALID_INPUT"
    assert env["error"]["details"] == {"field": "x"}
    assert env["meta"]["request_id"] == "r1"


def test_request_id_default_generated():
    rid = gen_request_id(None)
    assert rid.startswith("req_")
    assert gen_request_id("user-id") == "user-id"
