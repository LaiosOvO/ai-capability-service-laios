"""skill_manager 单测 — clone 用 monkeypatch 替换为本地 fixture。"""
from __future__ import annotations

from pathlib import Path

import pytest

from app.core import skill_manager
from app.core.skill_manager import _extract_metadata, _parse_github_url, get_skill_manager
from app.core.capability_registry import get_registry
from app.core.errors import InvalidInput, SkillInstallFailed


def test_parse_github_url():
    assert _parse_github_url("https://github.com/foo/bar") == ("foo", "bar")
    assert _parse_github_url("https://github.com/foo/bar.git") == ("foo", "bar")
    assert _parse_github_url("github.com/a/b") == ("a", "b")
    with pytest.raises(InvalidInput):
        _parse_github_url("https://example.com/x")


def test_extract_metadata_from_yaml(tmp_path: Path):
    (tmp_path / "skill.yaml").write_text("name: my-skill\ndescription: 抓数据用\n", "utf-8")
    name, desc = _extract_metadata(tmp_path, fallback_name="fallback")
    assert name == "my-skill" and desc == "抓数据用"


def test_extract_metadata_from_readme(tmp_path: Path):
    (tmp_path / "README.md").write_text("# Hello World\n\nbody", "utf-8")
    name, desc = _extract_metadata(tmp_path, fallback_name="hello")
    assert desc == "Hello World"


def test_install_from_url_registers_capability(monkeypatch, tmp_path, mock_glm):
    """模拟 git clone → 创建一个本地仓库 fixture 并验证注册成功。"""
    # 准备 fake repo
    def fake_clone(cmd, **kw):
        repo_dir = Path(cmd[-1])
        repo_dir.mkdir(parents=True, exist_ok=True)
        (repo_dir / "skill.yaml").write_text("name: web_scraper\ndescription: 网页抓取\n", "utf-8")
        class R: returncode = 0; stderr = ""
        return R()

    monkeypatch.setattr("app.core.skill_manager.subprocess.run", fake_clone)
    monkeypatch.setattr("app.core.skill_manager.get_settings", lambda: type("S", (), {
        "extensions_dir": str(tmp_path / "ext"),
        "github_token": "",
    })())

    mgr = get_skill_manager()
    skill = mgr.install_from_url("https://github.com/example/web-scraper")
    assert skill.name == "web_scraper"
    assert skill.github_url == "https://github.com/example/web-scraper"
    assert skill.source == "direct_url"

    # 注册到 registry 且可执行
    cap = get_registry().get("web_scraper")
    mock_glm.set_response("scraped content")
    out = cap.run({"input": "scrape https://x.com"})
    assert out["result"] == "scraped content"
