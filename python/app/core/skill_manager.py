"""动态 skill 安装器。

设计：
  - 输入 GitHub URL：clone → 读 skill.yaml/README → 用 PromptCapability 注册到 registry。
  - 输入 prompt：用 GLM 生成搜索词 → GitHub Search → LLM 排序 → 走 URL 流程。

接受用户反馈：skill 不需要执行任意代码，注册时只是把它"做成 prompt"——
  description 充当 system prompt，user input 直接传入。这样安全且统一。
"""
from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import httpx
import yaml

from app.capabilities import PromptCapability
from app.core.capability_registry import get_registry
from app.core.config import get_settings
from app.core.errors import InvalidInput, SkillInstallFailed
from app.llm import glm


@dataclass
class InstalledSkill:
    name: str
    github_url: str
    description: str
    local_path: str
    source: str  # "direct_url" | "prompt_search"


class SkillManager:
    def __init__(self) -> None:
        self._installed: dict[str, InstalledSkill] = {}

    def list(self) -> list[dict[str, Any]]:
        return [asdict(s) for s in self._installed.values()]

    def reload_from_disk(self) -> int:
        """启动时扫描 extensions/installed/，把以前装过的 skill 重新注册到 registry。

        识别条件：目录里有 .git 或 skill.yaml，则视为合法 skill。
        返回恢复的数量。
        """
        base = Path(get_settings().extensions_dir)
        if not base.exists():
            return 0
        count = 0
        for sub in base.iterdir():
            if not sub.is_dir():
                continue
            if not ((sub / ".git").exists() or (sub / "skill.yaml").exists()):
                continue
            name, description = _extract_metadata(sub, fallback_name=sub.name)
            if name in self._installed:
                continue
            skill = InstalledSkill(
                name=name,
                github_url="",
                description=description,
                local_path=str(sub),
                source="restored",
            )
            self._installed[name] = skill
            get_registry().register(
                PromptCapability(
                    name=name,
                    description=description,
                    system=(
                        f"你正在以「{name}」技能模式工作。技能说明：{description}\n"
                        "请基于用户输入产出该技能领域的高质量结果。只输出结果本身。"
                    ),
                    user_template="{input}",
                    required_fields=("input",),
                ),
                source=f"skill:{name}",
            )
            count += 1
        return count

    def install_from_url(self, github_url: str) -> InstalledSkill:
        return self._install(github_url, source="direct_url")

    def install_from_prompt(self, prompt: str) -> InstalledSkill:
        if not prompt.strip():
            raise InvalidInput("prompt 为空")
        url = self._search_best_repo(prompt)
        return self._install(url, source="prompt_search")

    # ---------- 内部 ----------

    def _install(self, github_url: str, *, source: str) -> InstalledSkill:
        owner, repo = _parse_github_url(github_url)
        target = Path(get_settings().extensions_dir) / repo
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            shutil.rmtree(target)
        try:
            subprocess.run(
                ["git", "clone", "--depth=1", github_url, str(target)],
                check=True, capture_output=True, text=True, timeout=60,
            )
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            raise SkillInstallFailed(
                f"git clone 失败: {github_url}",
                {"stderr": (getattr(e, "stderr", "") or str(e))[:500]},
            ) from e

        name, description = _extract_metadata(target, fallback_name=repo)
        skill = InstalledSkill(
            name=name,
            github_url=f"https://github.com/{owner}/{repo}",
            description=description,
            local_path=str(target),
            source=source,
        )
        self._installed[name] = skill

        # 用 PromptCapability 注册：description 当 system prompt，input 字段 = "input"
        cap = PromptCapability(
            name=name,
            description=description,
            system=(
                f"你正在以「{name}」技能模式工作。技能说明：{description}\n"
                "请基于用户输入产出该技能领域的高质量结果。只输出结果本身。"
            ),
            user_template="{input}",
            required_fields=("input",),
        )
        get_registry().register(cap, source=f"skill:{name}")
        return skill

    def _search_best_repo(self, prompt: str) -> str:
        keywords = self._llm_keywords(prompt)
        candidates = _github_search(keywords)
        if not candidates:
            raise SkillInstallFailed("GitHub 搜索无结果", {"keywords": keywords})
        try:
            picked = self._llm_pick(prompt, candidates)
        except Exception:
            picked = max(candidates, key=lambda r: r.get("stargazers_count", 0))
        return picked["html_url"]

    def _llm_keywords(self, prompt: str) -> str:
        sys = (
            "你帮用户在 GitHub 上找一个能完成某任务的开源仓库。"
            "请从用户描述提炼 3-6 个英文搜索关键词，用空格连接。只输出关键词。"
        )
        try:
            return glm.chat(sys, prompt)
        except Exception:
            words = re.findall(r"[A-Za-z]+", prompt)
            return " ".join(words[:6]) or prompt[:50]

    def _llm_pick(self, prompt: str, candidates: list[dict]) -> dict:
        listing = "\n".join(
            f"{i}. {c['full_name']} ⭐{c.get('stargazers_count',0)} — {c.get('description') or ''}"
            for i, c in enumerate(candidates[:10])
        )
        sys = "你在挑一个最匹配用户需求的 GitHub 仓库。只输出 0 开始的编号，不要解释。"
        user = f"用户需求: {prompt}\n候选:\n{listing}"
        ans = glm.chat(sys, user)
        m = re.search(r"\d+", ans)
        idx = min(int(m.group(0)) if m else 0, len(candidates) - 1)
        return candidates[idx]


# ---------- 辅助 ----------

_GITHUB_URL_RE = re.compile(
    r"^(?:https?://)?github\.com/([\w.\-]+)/([\w.\-]+?)(?:\.git)?/?$"
)


def _parse_github_url(url: str) -> tuple[str, str]:
    m = _GITHUB_URL_RE.match(url.strip())
    if not m:
        raise InvalidInput(f"不是合法的 GitHub URL: {url}")
    return m.group(1), m.group(2)


def _extract_metadata(repo_dir: Path, fallback_name: str) -> tuple[str, str]:
    """支持三种来源（与 LangChain Deep Agents / Anthropic Skills 对齐）：
       1. SKILL.md — YAML frontmatter (name, description)，markdown body 留作 system prompt
       2. skill.yaml — 纯 YAML
       3. README.md — 用一级标题做描述
    参考: https://github.com/langchain-ai/langchain-skills, https://github.com/anthropics/skills
    """
    # 1. SKILL.md frontmatter（Anthropic Skills 标准）
    for candidate in ("SKILL.md", "skill.md"):
        p = repo_dir / candidate
        if p.exists():
            name, desc = _parse_skill_md(p.read_text("utf-8", errors="ignore"))
            return name or fallback_name, desc or fallback_name

    # 2. 纯 skill.yaml
    yaml_path = repo_dir / "skill.yaml"
    if yaml_path.exists():
        try:
            data = yaml.safe_load(yaml_path.read_text("utf-8")) or {}
            return (
                str(data.get("name") or fallback_name),
                str(data.get("description") or ""),
            )
        except Exception:
            pass

    # 3. README 回退
    for candidate in ("README.md", "README", "Readme.md", "readme.md"):
        p = repo_dir / candidate
        if p.exists():
            text = p.read_text("utf-8", errors="ignore")
            first_line = next(
                (l.strip("# \n") for l in text.splitlines() if l.strip()),
                fallback_name,
            )
            return fallback_name, first_line[:300]
    return fallback_name, "无描述"


def _parse_skill_md(text: str) -> tuple[str | None, str | None]:
    """解析 SKILL.md 的 YAML frontmatter（被 --- 包围）。"""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, None
    fm_lines: list[str] = []
    for line in lines[1:]:
        if line.strip() == "---":
            break
        fm_lines.append(line)
    try:
        data = yaml.safe_load("\n".join(fm_lines)) or {}
        return data.get("name"), data.get("description")
    except Exception:
        return None, None


def _github_search(keywords: str, *, limit: int = 10) -> list[dict]:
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
            raise SkillInstallFailed(
                f"GitHub Search 返回 {r.status_code}",
                {"body": r.text[:300]},
            )
        return r.json().get("items", [])
    except httpx.RequestError as e:
        raise SkillInstallFailed(f"GitHub Search 网络错误: {e}") from e


_manager: SkillManager | None = None


def get_skill_manager() -> SkillManager:
    global _manager
    if _manager is None:
        _manager = SkillManager()
    return _manager


def reset_for_tests() -> None:
    global _manager
    _manager = None
