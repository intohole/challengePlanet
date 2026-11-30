"""F821 undefined-name 门挂载声明（S230 舰队续挂序列）。

实现单源在根仓 scripts/static_gate.py 原语，本文件只是挂载声明；
原语缺失时显式红，严禁 skip 静默放行。只拦 F821，不拦 F401。
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
_PRIMITIVE = Path(__file__).resolve().parents[2] / "scripts" / "static_gate.py"
SCAN_TARGETS = ('app', 'tests')


def _load_primitive() -> object:
    if not _PRIMITIVE.exists():
        raise AssertionError(f"F821 门原语缺失：{_PRIMITIVE}（防线失效禁止放行）")
    spec = importlib.util.spec_from_file_location("static_gate", _PRIMITIVE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_no_undefined_names() -> None:
    hits = _load_primitive().find_undefined_names(REPO_ROOT, SCAN_TARGETS)  # type: ignore[attr-defined]
    assert hits == [], (
        "存在未定义名（NameError 级隐患，r119 asyncio 管线异常同型）：\n" + "\n".join(hits)
    )
