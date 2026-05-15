"""MCP server 管理器。

最小有效设计：
  - 记录"已安装"的 MCP server 元数据（来源 GitHub URL / 启动命令）
  - 记录"已连接 (active)"的运行时状态
  - install_from_url / install_from_prompt 与 skill 同形态
  - 不实际 spawn 子进程（这是 90 分钟版本的取舍 — 留出钩子 _spawn）。
    生产里把 _spawn 接上 stdio MCP 协议或 langchain_mcp_adapters。

参考: scitara-cto/dynamic-mcp-server, mizchi/mcp-reloader, langchain-ai/langchain-mcp-adapters
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.errors import InvalidInput, MCPInstallFailed
from app.llm import glm


@dataclass
class InstalledMCP:
    name: str
    github_url: str
    description: str
    command: str  # 启动命令 (例如 "npx -y @modelcontextprotocol/server-filesystem")
    source: str  # "direct_url" | "prompt_search"
    active: bool = False


class MCPManager:
    def __init__(self) -> None:
        self._installed: dict[str, InstalledMCP] = {}

    def list(self) -> list[dict[str, Any]]:
        return [asdict(m) for m in self._installed.values()]

    def install_from_url(self, github_url: str) -> InstalledMCP:
        return self._register(github_url, source="direct_url")

    def install_from_prompt(self, prompt: str) -> InstalledMCP:
        if not prompt.strip():
            raise InvalidInput("prompt 为空")
        url = self._search_best(prompt)
        return self._register(url, source="prompt_search")

    def activate(self, name: str) -> InstalledMCP:
        if name not in self._installed:
            raise InvalidInput(f"MCP '{name}' 未安装")
        # 占位：实际生产里在此 _spawn 子进程并健康检查
        mcp = self._installed[name]
        self._installed[name] = InstalledMCP(**{**asdict(mcp), "active": True})
        return self._installed[name]

    # --------- 内部 ----------

    def _register(self, github_url: str, *, source: str) -> InstalledMCP:
        m = re.match(r"^(?:https?://)?github\.com/([\w.\-]+)/([\w.\-]+?)(?:\.git)?/?$", github_url.strip())
        if not m:
            raise InvalidInput(f"不是合法的 GitHub URL: {github_url}")
        owner, repo = m.group(1), m.group(2)
        # 描述通过 GitHub API 拉
        desc = _fetch_repo_description(owner, repo)
        command = _guess_command(repo)
        mcp = InstalledMCP(
            name=repo,
            github_url=f"https://github.com/{owner}/{repo}",
            description=desc,
            command=command,
            source=source,
        )
        self._installed[repo] = mcp
        return mcp

    def _search_best(self, prompt: str) -> str:
        # 关键词追加 "mcp server" 提高命中
        try:
            kw = glm.chat(
                "你帮用户在 GitHub 上找一个 MCP server 仓库。"
                "请生成 3-5 个英文搜索词（必须包含 mcp）。只输出关键词。",
                prompt,
            )
        except Exception:
            kw = f"mcp {prompt}"
        if "mcp" not in kw.lower():
            kw = f"mcp {kw}"
        items = _github_search(kw)
        if not items:
            raise MCPInstallFailed("没找到 MCP server 仓库", {"keywords": kw})
        return items[0]["html_url"]


def _fetch_repo_description(owner: str, repo: str) -> str:
    headers = {"Accept": "application/vnd.github+json"}
    token = get_settings().github_token
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        r = httpx.get(
            f"https://api.github.com/repos/{owner}/{repo}",
            headers=headers,
            timeout=15,
        )
        if r.status_code == 200:
            return r.json().get("description") or ""
    except httpx.RequestError:
        pass
    return ""


def _guess_command(repo: str) -> str:
    """启动命令的猜测；实际场景需要读 README。"""
    return f"npx -y {repo}"


def _github_search(keywords: str, limit: int = 5) -> list[dict]:
    headers = {"Accept": "application/vnd.github+json"}
    token = get_settings().github_token
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        r = httpx.get(
            "https://api.github.com/search/repositories",
            headers=headers,
            params={"q": keywords, "sort": "stars", "order": "desc", "per_page": limit},
            timeout=20,
        )
        if r.status_code != 200:
            raise MCPInstallFailed(f"GitHub Search {r.status_code}", {"body": r.text[:300]})
        return r.json().get("items", [])
    except httpx.RequestError as e:
        raise MCPInstallFailed(f"GitHub 搜索网络错误: {e}") from e


_manager: MCPManager | None = None


def get_mcp_manager() -> MCPManager:
    global _manager
    if _manager is None:
        _manager = MCPManager()
    return _manager


def reset_for_tests() -> None:
    global _manager
    _manager = None
