"""pytest 共用 fixture。"""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    """每個測試拿到一個全新的 app 與獨立的 SQLite 檔案。

    用 with 啟動 TestClient 才會執行 lifespan（建立資料庫、引擎與時鐘執行器）。
    """
    with TestClient(create_app(f"sqlite:///{tmp_path / 'test.db'}")) as test_client:
        yield test_client
