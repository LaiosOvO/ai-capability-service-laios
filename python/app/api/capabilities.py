"""POST /v1/capabilities/run"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core.capability_registry import get_registry
from app.core.envelope import fail, gen_request_id, stopwatch, success
from app.core.errors import InvalidInput, ServiceError

router = APIRouter(prefix="/v1/capabilities", tags=["capabilities"])


class RunBody(BaseModel):
    capability: str = Field(min_length=1)
    input: dict[str, Any] = Field(default_factory=dict)
    request_id: str | None = None


@router.post("/run")
def run_capability(body: RunBody):
    request_id = gen_request_id(body.request_id)
    with stopwatch() as sw:
        try:
            cap = get_registry().get(body.capability)
            data = cap.run(body.input)
            return success(data, request_id=request_id, capability=body.capability, elapsed_ms=sw.elapsed_ms)
        except ServiceError as e:
            return fail(
                e.code, e.message,
                request_id=request_id, capability=body.capability,
                elapsed_ms=sw.elapsed_ms, details=e.details,
            )
        except Exception as e:  # 最后兜底
            return fail(
                "INTERNAL_ERROR", f"{type(e).__name__}: {e}",
                request_id=request_id, capability=body.capability,
                elapsed_ms=sw.elapsed_ms,
            )


@router.get("")
def list_capabilities():
    """列出所有 capability（含动态注册的）。用于和 /v1/skills 对照查看。"""
    request_id = gen_request_id(None)
    with stopwatch() as sw:
        return success(
            {"capabilities": get_registry().list()},
            request_id=request_id, capability=None, elapsed_ms=sw.elapsed_ms,
        )
