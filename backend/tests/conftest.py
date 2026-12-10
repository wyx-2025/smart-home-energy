"""pytest 共用 fixture。"""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client() -> TestClient:
    """每個測試拿到一個全新的 app，用來模擬 HTTP 請求。"""
    return TestClient(create_app())
