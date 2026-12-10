"""設定端點：家庭、房間、裝置、住戶與作息的新增 / 修改 / 刪除（提案 3 Household configuration）。

每個端點都是「先改引擎（會檢查規則），成功後再寫回 SQLite」，兩邊保持一致。
PUT 同時用於新增和修改：id 不存在就新增，存在就修改。
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import ServiceDep, apply
from app.db import repository
from app.engine.domain import Device, RoutineEntry
from app.scenarios.loader import parse_hhmm
from app.schemas.requests import DeviceIn, HouseholdIn, ResidentIn, RoomIn, RoutineEntryIn
from app.schemas.state import StateOut

router = APIRouter(prefix="/api", tags=["configuration"])


@router.put("/household", response_model=StateOut)
async def update_household(body: HouseholdIn, service: ServiceDep) -> StateOut:
    """修改家庭容量與室外曲線，並保存。"""

    def command(engine):
        engine.set_outdoor_profile(body.outdoor_min_c, body.outdoor_max_c)
        engine.set_capacity(body.capacity_kw)

    return await apply(
        service, command, lambda s, e: repository.save_household(s, e.state.household)
    )


@router.put("/rooms/{room_id}", response_model=StateOut)
async def put_room(room_id: str, body: RoomIn, service: ServiceDep) -> StateOut:
    """新增或修改房間（目標溫度須在 16–30 °C）。"""
    return await apply(
        service,
        lambda e: e.upsert_room(room_id, body.name, body.target_temp_c, body.heat_leak_k),
        lambda s, e: repository.save_room(s, e.state.rooms[room_id]),
    )


@router.delete("/rooms/{room_id}", response_model=StateOut)
async def delete_room(room_id: str, service: ServiceDep) -> StateOut:
    """刪除房間；房間裡還有裝置或住戶會被拒絕。"""
    return await apply(
        service, lambda e: e.delete_room(room_id), lambda s, e: repository.delete_room(s, room_id)
    )


@router.put("/devices/{device_id}", response_model=StateOut)
async def put_device(device_id: str, body: DeviceIn, service: ServiceDep) -> StateOut:
    """新增或修改裝置規格；修改後的功率在下一次分配就生效。"""
    return await apply(
        service,
        lambda e: e.upsert_device(Device(id=device_id, **body.model_dump())),
        lambda s, e: repository.save_device(s, e.state.devices[device_id]),
    )


@router.delete("/devices/{device_id}", response_model=StateOut)
async def delete_device(device_id: str, service: ServiceDep) -> StateOut:
    """刪除裝置：離開佇列並釋放電力。"""
    return await apply(
        service,
        lambda e: e.delete_device(device_id),
        lambda s, e: repository.delete_device(s, device_id),
    )


@router.put("/residents/{resident_id}", response_model=StateOut)
async def put_resident(resident_id: str, body: ResidentIn, service: ServiceDep) -> StateOut:
    """新增住戶（location 為起始位置）或修改名字。"""
    return await apply(
        service,
        lambda e: e.upsert_resident(resident_id, body.name, body.location),
        lambda s, e: repository.save_resident(s, e.state.residents[resident_id]),
    )


@router.delete("/residents/{resident_id}", response_model=StateOut)
async def delete_resident(resident_id: str, service: ServiceDep) -> StateOut:
    """刪除住戶與他的作息。"""
    return await apply(
        service,
        lambda e: e.delete_resident(resident_id),
        lambda s, e: repository.delete_resident(s, resident_id),
    )


@router.put("/residents/{resident_id}/routine", response_model=StateOut)
async def put_routine(
    resident_id: str, body: list[RoutineEntryIn], service: ServiceDep
) -> StateOut:
    """整份取代住戶的每日作息。"""
    entries = [RoutineEntry(resident_id, parse_hhmm(x.time), x.location) for x in body]
    return await apply(
        service,
        lambda e: e.set_routine(resident_id, entries),
        lambda s, e: repository.save_routines(s, resident_id, entries),
    )
