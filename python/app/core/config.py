"""配置（从环境变量读取，dotenv 兼容）。"""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    glm_api_key: str = ""
    glm_base_url: str = "https://open.bigmodel.cn/api/coding/paas/v4"
    glm_model: str = "glm-4.6"
    github_token: str = ""

    # 扩展产物落地目录（相对项目根）
    extensions_dir: str = "app/extensions/installed"

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),  # 支持从 python/ 内部或仓库根启动
        env_file_encoding="utf-8",
        extra="ignore",
    )


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def reset_settings_for_tests() -> None:
    """测试用 — 清掉单例。"""
    global _settings
    _settings = None
