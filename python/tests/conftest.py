"""pytest 共享 fixtures。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

# 让 tests/ 能 import app
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def _env(monkeypatch, tmp_path):
    """所有测试默认拿到一个假的 GLM key + 隔离的扩展目录，避免读真实 .env / 真实磁盘 skill。"""
    monkeypatch.setenv("GLM_API_KEY", "test-key")
    monkeypatch.setenv("GLM_BASE_URL", "https://example.invalid/v1")
    monkeypatch.setenv("GLM_MODEL", "glm-4.6")
    monkeypatch.setenv("GITHUB_TOKEN", "")
    monkeypatch.setenv("EXTENSIONS_DIR", str(tmp_path / "ext"))
    # 单例清理
    from app.core import config, capability_registry, skill_manager, mcp_manager
    config.reset_settings_for_tests()
    capability_registry.reset_for_tests()
    skill_manager.reset_for_tests()
    mcp_manager.reset_for_tests()
    yield


@pytest.fixture
def mock_glm(monkeypatch):
    """把 glm.chat 替换为可控的桩。返回一个可以 set 返回值/捕获调用的对象。"""
    calls: list[tuple[str, str, dict]] = []
    response = {"value": "MOCK_OK"}

    def _fake_chat(system: str, user: str, **kwargs):
        calls.append((system, user, kwargs))
        return response["value"]

    monkeypatch.setattr("app.llm.glm.chat", _fake_chat)
    # 关键：业务模块在导入时是 `from app.llm import glm`，再用 `glm.chat(...)` 调，
    # 所以 patch `app.llm.glm.chat` 就够了。
    return type("Mock", (), {"calls": calls, "set_response": lambda self, v: response.update(value=v)})()
