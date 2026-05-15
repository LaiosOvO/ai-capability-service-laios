"""PromptCapability + registry 测试。"""
from __future__ import annotations

import pytest

from app.capabilities import BUILTIN_PROMPTS, PromptCapability
from app.core.capability_registry import get_registry
from app.core.errors import CapabilityNotFound, InvalidInput


def test_builtin_prompts_include_required():
    names = {c.name for c in BUILTIN_PROMPTS}
    assert "text_summary" in names
    assert "translate" in names


def test_prompt_capability_required_field(mock_glm):
    cap = next(c for c in BUILTIN_PROMPTS if c.name == "text_summary")
    with pytest.raises(InvalidInput):
        cap.run({"max_length": 50})  # 缺 text


def test_text_summary_invokes_glm_with_template(mock_glm):
    mock_glm.set_response("摘要文本")
    cap = next(c for c in BUILTIN_PROMPTS if c.name == "text_summary")
    out = cap.run({"text": "长文本……" * 10, "max_length": 30})
    assert out == {"result": "摘要文本"}
    system, user, kwargs = mock_glm.calls[0]
    assert "摘要" in system
    assert "不超过 30 字" in user
    assert kwargs.get("max_tokens") == 60


def test_registry_register_and_get(mock_glm):
    reg = get_registry()
    cap = PromptCapability(name="echo", description="echo", system="只复读", user_template="{text}", required_fields=("text",))
    reg.register(cap)
    assert reg.get("echo") is cap
    listing = reg.list()
    assert any(c["name"] == "echo" and c["active"] for c in listing)


def test_registry_not_found():
    reg = get_registry()
    with pytest.raises(CapabilityNotFound):
        reg.get("nonexistent")
