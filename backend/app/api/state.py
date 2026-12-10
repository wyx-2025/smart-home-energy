"""監看用的查詢端點：即時狀態、通知、決策紀錄（提案 3 Live monitoring）。"""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.api.deps import ServiceDep
from app.schemas.state import (
    LogEntryOut,
    NotificationOut,
    StateOut,
    log_entry_out,
    notification_out,
    state_out,
)

router = APIRouter(prefix="/api", tags=["monitoring"])


@router.get("/state", response_model=StateOut)
async def get_state(service: ServiceDep) -> StateOut:
    """整個系統目前的狀態（和 WebSocket 推送的內容相同）。"""
    return await service.read(state_out)


@router.get("/notifications", response_model=list[NotificationOut])
async def get_notifications(
    service: ServiceDep, after_id: int = Query(0, ge=0)
) -> list[NotificationOut]:
    """通知列表；after_id 只回傳編號比它大的（前端用來抓新的通知）。"""
    return await service.read(
        lambda e: [notification_out(n) for n in e.state.notifications if n.id > after_id]
    )


@router.get("/log", response_model=list[LogEntryOut])
async def get_log(service: ServiceDep, limit: int = Query(100, ge=1, le=1000)) -> list[LogEntryOut]:
    """決策紀錄，最新的在最前面。"""
    return await service.read(lambda e: [log_entry_out(x) for x in reversed(e.state.log[-limit:])])
