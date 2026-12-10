"""FastAPI 進入點：建立 app、掛上所有路由、在啟動 / 關閉時管理 SimulationService。

啟動方式（在 backend/ 資料夾內）：
    uv run uvicorn app.main:app --reload
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import config, control, health, simulation, state, ws
from app.config import settings
from app.engine.domain import DomainError, NotFoundError
from app.services.simulation import SimulationService


def create_app(database_url: str | None = None) -> FastAPI:
    """建立並設定 FastAPI 應用程式。測試時可以傳入另一個資料庫網址。"""
    service = SimulationService(database_url or settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # yield 之前 = 伺服器啟動時；yield 之後 = 伺服器關閉時
        await service.start()
        yield
        await service.stop()

    app = FastAPI(title=settings.app_name, debug=settings.debug, lifespan=lifespan)
    app.state.service = service

    # Flutter Web 開發時跑在另一個 port，需要允許跨來源請求
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(DomainError)
    async def domain_error(request: Request, exc: DomainError) -> JSONResponse:
        """引擎拒絕的輸入（提案 6.9 Invalid input）→ 400；找不到 id → 404。"""
        status = 404 if isinstance(exc, NotFoundError) else 400
        return JSONResponse(status_code=status, content={"detail": str(exc)})

    for module in (health, state, config, control, simulation, ws):
        app.include_router(module.router)
    return app


app = create_app()
