"""POST /v1/agent/chat — LangChain Skills (progressive disclosure) 模式实现。

对齐 LangChain 官方文档:
  https://docs.langchain.com/oss/python/langchain/multi-agent/skills
  https://docs.langchain.com/oss/python/langchain/multi-agent/skills-sql-assistant

核心思想（progressive disclosure）:
  - skill 的 description（1-2 句话）始终注入 system prompt — 让 agent 知道有什么
  - skill 的 content（完整指令）只在 agent 主动调用 load_skill 工具时按需载入
  - 注入用 system prompt 拼接（等价于 LangChain Middleware 的写法，
    我们用的是 create_tool_calling_agent，没用 v1 的 AgentMiddleware；
    在 prompt 模板里直接拼 skill descriptions 起到同样作用）

我们的 capability registry 同时充当 skills registry —
  - description = registry 里的 description
  - content = 跑 capability 时的完整 system prompt（即 skill 自身的 prompt 蓝图）
"""
from __future__ import annotations

import json

from fastapi import APIRouter
from langchain.agents import create_agent
from langchain_core.tools import StructuredTool
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from app.capabilities import PromptCapability
from app.core.capability_registry import get_registry
from app.core.config import get_settings
from app.core.envelope import fail, gen_request_id, stopwatch, success
from app.core.errors import ServiceError

router = APIRouter(prefix="/v1/agent", tags=["agent"])


class ChatBody(BaseModel):
    message: str = Field(min_length=1)
    request_id: str | None = None


def _build_skill_directory() -> list[dict]:
    """构造 skill 目录：name + description + content。

    content 用 capability 自带的 system prompt（如果有），否则用 description 兜底。
    这与 LangChain SQL 教程里 `SKILLS` 列表的结构一致。
    """
    reg = get_registry()
    out: list[dict] = []
    for ci in reg.list():
        cap = reg.get(ci["name"])  # 注意：会标 active；可接受副作用
        content = getattr(cap, "system", "") or ci["description"] or ci["name"]
        out.append({
            "name": ci["name"],
            "description": ci["description"] or ci["name"],
            "content": content,
        })
    return out


def _make_load_skill_tool(skills: list[dict]) -> StructuredTool:
    """单一 load_skill 工具，按 progressive disclosure 思想：
    description 默认告诉 agent 有哪些 skill；agent 想用某个 skill 时主动调本工具拿全文。"""
    name_to_skill = {s["name"]: s for s in skills}

    def load_skill(skill_name: str) -> str:
        sk = name_to_skill.get(skill_name)
        if not sk:
            return f"未找到 skill '{skill_name}'。可用: {', '.join(name_to_skill)}"
        return f"已加载 skill「{skill_name}」:\n\n{sk['content']}"

    return StructuredTool.from_function(
        name="load_skill",
        description="加载指定 skill 的完整指令。skill_name 必须是系统已注册的 skill 名。",
        func=load_skill,
    )


def _make_run_skill_tool() -> StructuredTool:
    """run_skill 工具：装载完之后真正"执行"一个 capability。
    agent 决定哪个 skill 跑、传什么 input。"""
    reg = get_registry()

    def run_skill(skill_name: str, input_text: str) -> str:
        try:
            cap = reg.get(skill_name)
            # 内置能力按字段映射；动态 skill 都用 input 字段
            payload = {"input": input_text, "text": input_text}
            return json.dumps(cap.run(payload), ensure_ascii=False)
        except ServiceError as e:
            return f"error: {e.code}: {e.message}"
        except Exception as e:
            return f"error: {e}"

    return StructuredTool.from_function(
        name="run_skill",
        description=(
            "执行一个 skill。参数: skill_name (要跑的 skill 名), "
            "input_text (传给该 skill 的输入文本)。"
        ),
        func=run_skill,
    )


def _build_system_prompt(skills: list[dict]) -> str:
    """skill 描述目录注入 system prompt。每次请求构建一次 — 装新 skill 后立刻可见。"""
    lines = [f"- **{s['name']}**: {s['description']}" for s in skills]
    catalog = "\n".join(lines) if lines else "（暂无）"
    return (
        "你是一个调度型助手，能根据用户任务选择并使用 skill。\n\n"
        "## 可用 Skill 目录\n\n"
        f"{catalog}\n\n"
        "## 工作流程\n"
        "1. 看任务匹配哪个 skill。\n"
        "2. 不确定 skill 详细能力时，先调 load_skill 拿全文。\n"
        "3. 决定 skill 后，调 run_skill(skill_name, input_text) 执行；input_text 是用户原文或加工后的文本。\n"
        "4. 把结果整理给用户。如果没有合适 skill 就直接回答。"
    )


@router.post("/chat")
def chat(body: ChatBody):
    request_id = gen_request_id(body.request_id)
    with stopwatch() as sw:
        settings = get_settings()
        if not settings.glm_api_key:
            return fail("LLM_ERROR", "GLM_API_KEY 未配置", request_id, None, sw.elapsed_ms)

        try:
            llm = ChatOpenAI(
                api_key=settings.glm_api_key,
                base_url=settings.glm_base_url,
                model=settings.glm_model,
                temperature=0.2,
                timeout=90,
            )
            skills = _build_skill_directory()
            tools = [_make_load_skill_tool(skills), _make_run_skill_tool()]
            system_prompt = _build_system_prompt(skills)

            # LangChain v1 API: create_agent(model, tools, system_prompt)
            agent = create_agent(llm, tools, system_prompt=system_prompt)
            result = agent.invoke({"messages": [("user", body.message)]})

            # 从 messages 末尾的 AIMessage 提取回答
            final_messages = result.get("messages", [])
            answer = ""
            for m in reversed(final_messages):
                content = getattr(m, "content", None)
                if isinstance(content, str) and content.strip():
                    answer = content
                    break
                if isinstance(content, list):
                    parts = [p.get("text", "") for p in content if isinstance(p, dict)]
                    answer = " ".join(p for p in parts if p)
                    if answer:
                        break

            return success(
                {
                    "answer": answer,
                    "skill_catalog": [s["name"] for s in skills],
                },
                request_id=request_id, capability=None, elapsed_ms=sw.elapsed_ms,
            )
        except ServiceError as e:
            return fail(e.code, e.message, request_id, None, sw.elapsed_ms, e.details)
        except Exception as e:
            return fail("LLM_ERROR", f"{type(e).__name__}: {e}", request_id, None, sw.elapsed_ms)
