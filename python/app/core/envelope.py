"""统一响应封装 (envelope)。"""
from __future__ import annotations

import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, Field


class Meta(BaseModel):
    """所有响应的 meta 字段。"""
    request_id: str
    capability: str | None = None
    elapsed_ms: int


class ErrorBody(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class SuccessEnvelope(BaseModel):
    ok: bool = True
    data: dict[str, Any]
    meta: Meta


class ErrorEnvelope(BaseModel):
    ok: bool = False
    error: ErrorBody
    meta: Meta


@dataclass
class Stopwatch:
    """记录耗时；用 with 语法获取毫秒。"""
    start: float

    @property
    def elapsed_ms(self) -> int:
        return int((time.perf_counter() - self.start) * 1000)


@contextmanager
def stopwatch():
    yield Stopwatch(start=time.perf_counter())


def gen_request_id(provided: str | None) -> str:
    """没传就生成；带前缀方便日志关联。"""
    return provided if provided else f"req_{uuid.uuid4().hex[:12]}"


def success(data: dict[str, Any], request_id: str, capability: str | None, elapsed_ms: int) -> dict:
    return SuccessEnvelope(
        data=data,
        meta=Meta(request_id=request_id, capability=capability, elapsed_ms=elapsed_ms),
    ).model_dump()


def fail(
    code: str,
    message: str,
    request_id: str,
    capability: str | None,
    elapsed_ms: int,
    details: dict[str, Any] | None = None,
) -> dict:
    return ErrorEnvelope(
        error=ErrorBody(code=code, message=message, details=details or {}),
        meta=Meta(request_id=request_id, capability=capability, elapsed_ms=elapsed_ms),
    ).model_dump()
