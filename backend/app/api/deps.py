"""路由共用的工具：取得 SimulationService、把「指令」包成「執行後回傳最新狀態」。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import Depends, Request
from sqlmodel import Session

from app.engine.engine import Engine
from app.engine.scheduler import next_daily
from app.scenarios.loader import parse_hhmm
from app.schemas.state import StateOut, state_out
from app.services.simulation import SimulationService


def get_service(request: Request) -> SimulationService:
    """從 app.state 取出啟動時建立的 SimulationService。"""
    return request.app.state.service


# 在路由參數寫 `service: ServiceDep`，FastAPI 就會自動呼叫 get_service 注入
ServiceDep = Annotated[SimulationService, Depends(get_service)]


async def apply(
    service: SimulationService,
    command: Callable[[Engine], Any],
    persist: Callable[[Session, Engine], None] | None = None,
) -> StateOut:
    """執行指令（可選擇寫回資料庫），回傳執行後的完整狀態。"""

    def run(engine: Engine) -> StateOut:
        command(engine)
        return state_out(engine)

    return await service.execute(run, persist)


def upcoming_minute(now: int, hhmm: str, *, after: int | None = None) -> int:
    """把 HH:MM 換成模擬分鐘：從 now 起（含 now）第一次到達的那一分鐘。

    給 after 時改成「after 之後（不含）」第一次到達，用來算保留的結束時間。
    """
    minute_of_day = parse_hhmm(hhmm)
    if after is not None:
        return next_daily(after, minute_of_day)
    return next_daily(now - 1, minute_of_day)
