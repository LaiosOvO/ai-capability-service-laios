"""Capability 注册表 — 内存单例。

duck typing: 注册对象只需要 `.name` / `.description` / `.run(payload)` 三个属性，
不强制继承基类 — 这样内置 PromptCapability 和动态安装的 skill 都能注册。
"""
from __future__ import annotations

from threading import RLock
from typing import Any, Protocol, runtime_checkable

from app.core.errors import CapabilityNotFound


@runtime_checkable
class CapabilityLike(Protocol):
    name: str
    description: str
    def run(self, payload: dict[str, Any]) -> dict[str, Any]: ...


class CapabilityRegistry:
    """线程安全注册表。

    `source` 字段标识 capability 来自哪：
      - "builtin"：随应用启动注册
      - "skill:<name>"：通过 /v1/skills/install 动态注册
    """

    def __init__(self) -> None:
        self._lock = RLock()
        self._items: dict[str, tuple[CapabilityLike, str]] = {}
        self._active: set[str] = set()  # 最近调用过的 name 集合

    def register(self, cap: CapabilityLike, *, source: str = "builtin") -> None:
        with self._lock:
            self._items[cap.name] = (cap, source)

    def unregister(self, name: str) -> bool:
        with self._lock:
            return self._items.pop(name, None) is not None

    def get(self, name: str) -> CapabilityLike:
        with self._lock:
            item = self._items.get(name)
            if item is None:
                raise CapabilityNotFound(name)
            self._active.add(name)
            return item[0]

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                {
                    "name": cap.name,
                    "description": cap.description,
                    "source": source,
                    "active": cap.name in self._active,
                }
                for cap, source in self._items.values()
            ]


_registry: CapabilityRegistry | None = None


def get_registry() -> CapabilityRegistry:
    global _registry
    if _registry is None:
        _registry = CapabilityRegistry()
    return _registry


def reset_for_tests() -> None:
    global _registry
    _registry = None
