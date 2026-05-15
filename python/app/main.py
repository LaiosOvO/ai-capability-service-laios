"""FastAPI 入口。"""
from __future__ import annotations

import logging
import os
import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api import agent as agent_api
from app.api import capabilities as capabilities_api
from app.api import mcp as mcp_api
from app.api import skills as skills_api
from app.capabilities import BUILTIN_PROMPTS
from app.core.capability_registry import get_registry
from app.core.envelope import fail, gen_request_id

logger = logging.getLogger("ai-capability-service")
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))


def create_app() -> FastAPI:
    app = FastAPI(
        title="AI 能力统一调用服务",
        version="0.1.0",
        description="POST /v1/capabilities/run · 动态 skill / MCP 扩展",
    )

    # 内置 prompt capabilities 注册（一行配置 = 一个能力）
    reg = get_registry()
    for cap in BUILTIN_PROMPTS:
        reg.register(cap)

    # 启动时扫描 extensions/installed/，恢复历史装过的 skill —
    # 实现"每次下载新的就刷新实例加载的 skills"。
    try:
        from app.core.skill_manager import get_skill_manager
        restored = get_skill_manager().reload_from_disk()
        if restored:
            logger.info("已从磁盘恢复 %d 个 skill", restored)
    except Exception as e:  # 不能因为磁盘扫描问题影响启动
        logger.warning("skill 磁盘扫描失败: %s", e)

    app.include_router(capabilities_api.router)
    app.include_router(skills_api.router)
    app.include_router(mcp_api.router)
    app.include_router(agent_api.router)

    @app.middleware("http")
    async def access_log(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        ms = int((time.perf_counter() - start) * 1000)
        logger.info(
            "%s %s -> %d (%dms)",
            request.method, request.url.path, response.status_code, ms,
        )
        return response

    @app.exception_handler(Exception)
    async def fallback_handler(request: Request, exc: Exception):
        logger.exception("未捕获异常 %s", exc)
        return JSONResponse(
            status_code=500,
            content=fail("INTERNAL_ERROR", str(exc),
                         request_id=gen_request_id(None), capability=None, elapsed_ms=0),
        )

    @app.get("/health")
    def health():
        return {"ok": True, "service": "python"}

    return app


app = create_app()
