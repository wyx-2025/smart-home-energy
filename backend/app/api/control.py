"""住戶操作：開關裝置、延後佇列、優先保留、排程啟動（提案 3、6.4、6.7）。

這些是執行期操作，不寫入資料庫。
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import ServiceDep, apply, upcoming_minute
from app.engine.engine import Engine
from app.schemas.requests import HoldIn, LevelIn, ScheduleIn
from app.schemas.state import RequestResultOut, RunNowOut, StateOut

router = APIRouter(prefix="/api", tags=["resident actions"])


@router.post("/devices/{device_id}/level", response_model=RequestResultOut)
async def request_level(device_id: str, body: LevelIn, service: ServiceDep) -> RequestResultOut:
    """開關裝置或調整檔位；結果由負載管理器決定（可能排隊、被降檔或被拒絕）。"""
    result = await service.execute(lambda e: e.request_level(device_id, body.level))
    return RequestResultOut(**vars(result))


@router.post("/queue/{device_id}/front", response_model=StateOut)
async def move_to_front(device_id: str, service: ServiceDep) -> StateOut:
    """把佇列中的裝置移到最前面。"""
    return await apply(service, lambda e: e.move_to_front(device_id))


@router.post("/queue/{device_id}/run-now", response_model=RunNowOut)
async def run_now(device_id: str, service: ServiceDep) -> RunNowOut:
    """下令立即執行；容量不足時指令保留，等有電優先啟動。"""
    started = await service.execute(lambda e: e.run_now(device_id))
    return RunNowOut(device_id=device_id, started=started)


@router.delete("/queue/{device_id}", response_model=StateOut)
async def cancel_queued(device_id: str, service: ServiceDep) -> StateOut:
    """取消排隊中的裝置。"""
    return await apply(service, lambda e: e.cancel_queued(device_id))


@router.put("/rooms/{room_id}/hold", response_model=StateOut)
async def set_hold(room_id: str, body: HoldIn, service: ServiceDep) -> StateOut:
    """設定房間優先保留（每房一個，新的取代舊的）。時間是接下來第一次到達的 HH:MM。"""

    def command(engine: Engine) -> None:
        now = engine.state.minute
        start = upcoming_minute(now, body.start) if body.start else None
        end = upcoming_minute(now, body.end, after=start if start is not None else now)
        engine.set_hold(room_id, end, start)

    return await apply(service, command)


@router.delete("/rooms/{room_id}/hold", response_model=StateOut)
async def cancel_hold(room_id: str, service: ServiceDep) -> StateOut:
    """取消優先保留。"""
    return await apply(service, lambda e: e.cancel_hold(room_id))


@router.post("/schedules", response_model=StateOut)
async def add_schedule(body: ScheduleIn, service: ServiceDep) -> StateOut:
    """排程在接下來第一次到達 at 時啟動裝置。"""

    def command(engine: Engine) -> None:
        start = upcoming_minute(engine.state.minute, body.at, after=engine.state.minute)
        engine.add_schedule(body.device_id, start, body.level)

    return await apply(service, command)


@router.delete("/schedules/{schedule_id}", response_model=StateOut)
async def remove_schedule(schedule_id: str, service: ServiceDep) -> StateOut:
    """刪除尚未觸發的排程。"""
    return await apply(service, lambda e: e.remove_schedule(schedule_id))
