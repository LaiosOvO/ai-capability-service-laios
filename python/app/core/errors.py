"""服务统一异常 + 错误码。"""
from __future__ import annotations


class ErrorCode:
    CAPABILITY_NOT_FOUND = "CAPABILITY_NOT_FOUND"
    INVALID_INPUT = "INVALID_INPUT"
    LLM_ERROR = "LLM_ERROR"
    SKILL_INSTALL_FAILED = "SKILL_INSTALL_FAILED"
    MCP_INSTALL_FAILED = "MCP_INSTALL_FAILED"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class ServiceError(Exception):
    """业务异常基类；FastAPI 全局 handler 转 envelope。"""

    def __init__(self, code: str, message: str, details: dict | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}


class CapabilityNotFound(ServiceError):
    def __init__(self, name: str):
        super().__init__(
            ErrorCode.CAPABILITY_NOT_FOUND,
            f"capability '{name}' 未注册",
            {"capability": name},
        )


class InvalidInput(ServiceError):
    def __init__(self, message: str, details: dict | None = None):
        super().__init__(ErrorCode.INVALID_INPUT, message, details)


class LLMError(ServiceError):
    def __init__(self, message: str, details: dict | None = None):
        super().__init__(ErrorCode.LLM_ERROR, message, details)


class SkillInstallFailed(ServiceError):
    def __init__(self, message: str, details: dict | None = None):
        super().__init__(ErrorCode.SKILL_INSTALL_FAILED, message, details)


class MCPInstallFailed(ServiceError):
    def __init__(self, message: str, details: dict | None = None):
        super().__init__(ErrorCode.MCP_INSTALL_FAILED, message, details)
