"""GET /v1/mcp/servers, POST /v1/mcp/install, POST /v1/mcp/{name}/activate"""
from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter
from pydantic import BaseModel, Field, model_validator

from app.core.envelope import fail, gen_request_id, stopwatch, success
from app.core.errors import ServiceError
from app.core.mcp_manager import get_mcp_manager

router = APIRouter(prefix="/v1/mcp", tags=["mcp"])


class InstallBody(BaseModel):
    github_url: str | None = Field(default=None)
    prompt: str | None = Field(default=None)

    @model_validator(mode="after")
    def _xor(self):
        if bool(self.github_url) == bool(self.prompt):
            raise ValueError("github_url 和 prompt 必须二选一")
        return self


@router.get("/servers")
def list_servers():
    request_id = gen_request_id(None)
    with stopwatch() as sw:
        items = get_mcp_manager().list()
        return success(
            {
                "installed": items,
                "active": [m["name"] for m in items if m.get("active")],
                "count": len(items),
            },
            request_id=request_id, capability=None, elapsed_ms=sw.elapsed_ms,
        )


@router.post("/install")
def install_mcp(body: InstallBody):
    request_id = gen_request_id(None)
    with stopwatch() as sw:
        try:
            mgr = get_mcp_manager()
            if body.github_url:
                m = mgr.install_from_url(body.github_url)
            else:
                m = mgr.install_from_prompt(body.prompt or "")
            return success(asdict(m), request_id=request_id, capability=None, elapsed_ms=sw.elapsed_ms)
        except ServiceError as e:
            return fail(e.code, e.message, request_id=request_id, capability=None,
                        elapsed_ms=sw.elapsed_ms, details=e.details)


@router.post("/{name}/activate")
def activate_mcp(name: str):
    request_id = gen_request_id(None)
    with stopwatch() as sw:
        try:
            m = get_mcp_manager().activate(name)
            return success(asdict(m), request_id=request_id, capability=None, elapsed_ms=sw.elapsed_ms)
        except ServiceError as e:
            return fail(e.code, e.message, request_id=request_id, capability=None,
                        elapsed_ms=sw.elapsed_ms, details=e.details)
