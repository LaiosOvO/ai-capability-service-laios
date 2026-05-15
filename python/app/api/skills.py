"""GET /v1/skills, POST /v1/skills/install"""
from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter
from pydantic import BaseModel, Field, model_validator

from app.core.capability_registry import get_registry
from app.core.envelope import fail, gen_request_id, stopwatch, success
from app.core.errors import InvalidInput, ServiceError
from app.core.skill_manager import get_skill_manager

router = APIRouter(prefix="/v1/skills", tags=["skills"])


class InstallBody(BaseModel):
    github_url: str | None = Field(default=None)
    prompt: str | None = Field(default=None)

    @model_validator(mode="after")
    def _xor(self):
        if bool(self.github_url) == bool(self.prompt):
            raise ValueError("github_url 和 prompt 必须二选一")
        return self


@router.get("")
def list_skills():
    request_id = gen_request_id(None)
    with stopwatch() as sw:
        installed = get_skill_manager().list()
        # 「正在使用」= capability registry 标记 active 且来源是 skill
        active_caps = [c for c in get_registry().list() if c["source"].startswith("skill:") and c["active"]]
        return success(
            {
                "installed": installed,
                "active": [c["name"] for c in active_caps],
                "count": len(installed),
            },
            request_id=request_id, capability=None, elapsed_ms=sw.elapsed_ms,
        )


@router.post("/install")
def install_skill(body: InstallBody):
    request_id = gen_request_id(None)
    with stopwatch() as sw:
        try:
            mgr = get_skill_manager()
            if body.github_url:
                installed = mgr.install_from_url(body.github_url)
            else:
                installed = mgr.install_from_prompt(body.prompt or "")
            return success(asdict(installed), request_id=request_id, capability=None, elapsed_ms=sw.elapsed_ms)
        except ServiceError as e:
            return fail(e.code, e.message, request_id=request_id, capability=None,
                        elapsed_ms=sw.elapsed_ms, details=e.details)
