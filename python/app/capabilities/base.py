"""统一 prompt 驱动的 Capability。

设计要点（接受用户反馈后简化）：
  - 不再为每个能力单独写类。
  - 一个 capability = 一个 (name, description, system_prompt, user_template) 元组。
  - 内置能力在 `BUILTIN_PROMPTS` 里以配置形式声明。
  - 动态安装的 skill 在 skill_manager 里构造同一种实例。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.core.errors import InvalidInput, LLMError
from app.llm import glm


@dataclass(frozen=True)
class PromptCapability:
    """所有能力都长这样：传不同 prompt 就是不同能力。"""
    name: str
    description: str
    system: str
    user_template: str             # 可用 {field} 占位符引用 input 字段
    required_fields: tuple[str, ...] = ()
    max_tokens_field: str | None = None   # 若指定，从 input 取该字段值×2 作为 max_tokens

    def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        # 校验必填
        for f in self.required_fields:
            v = payload.get(f)
            if v is None or (isinstance(v, str) and not v.strip()):
                raise InvalidInput(f"{f} 必填", {"field": f})
        # 填模板：缺省字段用空串避免 KeyError
        safe = {k: (payload.get(k, "") or "") for k in _template_fields(self.user_template)}
        user = self.user_template.format(**safe)

        kwargs: dict[str, Any] = {}
        if self.max_tokens_field:
            try:
                kwargs["max_tokens"] = int(payload.get(self.max_tokens_field) or 256) * 2
            except (TypeError, ValueError):
                kwargs["max_tokens"] = 512

        result = glm.chat(self.system, user, **kwargs)
        return {"result": result}


def _template_fields(tpl: str) -> set[str]:
    """提取模板中的 {name} 占位符。"""
    import re as _re
    return set(_re.findall(r"\{(\w+)\}", tpl))


# ---------- 内置能力声明 ----------
# 新增内置能力 = 这里加一条配置即可。

BUILTIN_PROMPTS: list[PromptCapability] = [
    PromptCapability(
        name="text_summary",
        description="长文本摘要",
        system=(
            "你是专业的文本摘要助手。请用简洁、准确、客观的中文为用户输入的文本生成摘要，"
            "保留关键信息和数字。"
        ),
        user_template="请将以下文本压缩为不超过 {max_length} 字的摘要：\n\n{text}",
        required_fields=("text",),
        max_tokens_field="max_length",
    ),
    PromptCapability(
        name="translate",
        description="文本翻译",
        system="你是专业翻译。把用户文本翻译为目标语言，只输出译文，不要解释、不要原文。",
        user_template="目标语言: {target_lang}\n\n原文:\n{text}",
        required_fields=("text",),
    ),
]
