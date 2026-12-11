"""FastAPI 進入點：建立 app、掛上所有路由、在啟動 / 關閉時管理 SimulationService。

啟動方式（在 backend/ 資料夾內）：
    uv run uvicorn app.main:app --reload

如果已經執行過 flutter build web，打開 http://127.0.0.1:8000 就是前端畫面。
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import config, control, health, simulation, state, ws
from app.config import settings
from app.engine.domain import DomainError, NotFoundError
from app.services.simulation import SimulationService


def create_app(database_url: str | None = None, web_dir: str | None = None) -> FastAPI:
    """建立並設定 FastAPI 應用程式。測試時可以傳入另一個資料庫網址與網頁資料夾。"""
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
    _serve_web(app, Path(web_dir or settings.web_dir))
    return app


def _serve_web(app: FastAPI, directory: Path) -> None:
    """把建置好的 Flutter 網頁掛在 /（要放在所有 API 路由之後，API 才會優先比對）。"""
    if (directory / "index.html").is_file():
        app.mount("/", StaticFiles(directory=directory, html=True), name="web")
        return

    @app.get("/", include_in_schema=False)
    def no_web() -> dict[str, str]:
        """還沒建置前端時，告訴使用者怎麼做。"""
        return {
            "message": "後端已啟動。前端尚未建置：在 frontend/ 執行 flutter build web，"
            "或用 flutter run -d chrome 開發。API 文件在 /docs。"
        }


app = create_app()
