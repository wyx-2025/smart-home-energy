"""架構規則測試：引擎不可依賴 Web 層，確保它能獨立測試且保持決定性。"""

import ast
from pathlib import Path

ENGINE_DIR = Path(__file__).resolve().parents[2] / "app" / "engine"
FORBIDDEN = ("fastapi", "starlette", "sqlmodel", "sqlalchemy", "app.api", "app.db", "app.services")


def _imported_modules(path: Path) -> set[str]:
    """回傳一個 .py 檔案裡 import 的所有模組名稱。"""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


def test_engine_does_not_import_web_layer():
    for path in ENGINE_DIR.rglob("*.py"):
        for module in _imported_modules(path):
            assert not module.startswith(FORBIDDEN), f"{path.name} 不可 import {module}"
