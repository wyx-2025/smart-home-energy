"""FastAPI 進入點：建立 app 並掛上所有路由。

啟動方式（在 backend/ 資料夾內）：
    uv run uvicorn app.main:app --reload
"""

from fastapi import FastAPI

from app.api import health
from app.config import settings


def create_app() -> FastAPI:
    """建立並設定 FastAPI 應用程式。寫成函式方便測試時建立乾淨的 app。"""
    app = FastAPI(title=settings.app_name, debug=settings.debug)
    app.include_router(health.router)
    return app


app = create_app()
