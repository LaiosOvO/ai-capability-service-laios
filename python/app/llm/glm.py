"""GLM (智谱 Coding Plan) 调用封装；OpenAI 兼容协议。

我们走 langchain-openai 的 ChatOpenAI，base_url 指向 GLM coding plan。
单独抽出一个薄壳是为了：
  - 测试时可被 monkeypatch
  - 后续可换 langchain_community.chat_models.ChatZhipuAI
"""
from __future__ import annotations

from functools import lru_cache

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.core.config import get_settings
from app.core.errors import LLMError


@lru_cache(maxsize=1)
def _client() -> ChatOpenAI:
    settings = get_settings()
    if not settings.glm_api_key:
        raise LLMError("GLM_API_KEY 未配置")
    return ChatOpenAI(
        api_key=settings.glm_api_key,
        base_url=settings.glm_base_url,
        model=settings.glm_model,
        temperature=0.3,
        timeout=60,
    )


def chat(system: str, user: str, *, max_tokens: int | None = None) -> str:
    """同步调用，返回纯文本。失败抛 LLMError。"""
    try:
        kwargs = {}
        if max_tokens:
            kwargs["max_tokens"] = max_tokens
        resp = _client().invoke([SystemMessage(content=system), HumanMessage(content=user)], **kwargs)
        return (resp.content or "").strip()
    except LLMError:
        raise
    except Exception as e:  # langchain 异常树太杂，统一包一层
        raise LLMError(f"GLM 调用失败: {e}") from e


def reset_client_for_tests() -> None:
    _client.cache_clear()
