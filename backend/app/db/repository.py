"""設定的讀寫：資料庫 ⇄ 種子格式 dict ⇄ SimulationState（提案 5.1）。

資料流：
- 啟動：load_state() 讀出設定（空的就先寫入種子）→ build_state() 建出引擎狀態
- 重置：reset_to_seed() 清空設定表、重新寫入 seed.json，再建出全新狀態
- 修改設定：API（第 12 步）先改引擎，再呼叫 save_* / delete_* 把同一份變更寫回資料庫
"""

from __future__ import annotations

from typing import Any

from sqlmodel import Session, delete, select

from app.db.models import DeviceRow, HouseholdRow, ResidentRow, RoomRow, RoutineRow
from app.engine.domain import Device, Household, Resident, Room, RoutineEntry
from app.engine.state import SimulationState
from app.scenarios.loader import build_state, read_seed

# 刪除時要先刪「被參照的」：作息 → 住戶 → 裝置 → 房間 → 家庭
_TABLES_CHILD_FIRST = (RoutineRow, ResidentRow, DeviceRow, RoomRow, HouseholdRow)


def has_config(session: Session) -> bool:
    """資料庫裡是否已經有設定（以家庭那一列是否存在判斷）。"""
    return session.get(HouseholdRow, 1) is not None


def write_config(session: Session, data: dict[str, Any]) -> None:
    """用種子格式的 dict 取代資料庫裡全部的設定。"""
    for table in _TABLES_CHILD_FIRST:
        session.exec(delete(table))
    household = data["household"]
    session.add(
        HouseholdRow(
            start_time=data.get("start_time", "00:00"),
            capacity_kw=household["capacity_kw"],
            outdoor_min_c=household.get("outdoor_min_c", 26.0),
            outdoor_max_c=household.get("outdoor_max_c", 35.0),
        )
    )
    session.add_all(RoomRow(**room) for room in data.get("rooms", []))
    session.add_all(DeviceRow(**device) for device in data.get("devices", []))
    session.add_all(ResidentRow(**resident) for resident in data.get("residents", []))
    session.add_all(RoutineRow(**entry) for entry in data.get("routines", []))
    session.commit()


def read_config(session: Session) -> dict[str, Any]:
    """把資料庫設定讀成和 seed.json 相同格式的 dict，可直接交給 build_state。"""
    household = session.get(HouseholdRow, 1)
    if household is None:
        raise LookupError("資料庫還沒有設定，請先呼叫 load_state 或 reset_to_seed")
    return {
        "start_time": household.start_time,
        "household": household.model_dump(exclude={"id", "start_time"}),
        "rooms": [row.model_dump() for row in session.exec(select(RoomRow).order_by(RoomRow.id))],
        "devices": [
            row.model_dump() for row in session.exec(select(DeviceRow).order_by(DeviceRow.id))
        ],
        "residents": [
            row.model_dump() for row in session.exec(select(ResidentRow).order_by(ResidentRow.id))
        ],
        "routines": [
            row.model_dump(exclude={"id"})
            for row in session.exec(
                select(RoutineRow).order_by(RoutineRow.resident_id, RoutineRow.time)
            )
        ],
    }


def load_state(session: Session) -> SimulationState:
    """啟動時使用：有設定就讀出來，沒有就先寫入種子。回傳全新的模擬狀態。"""
    if not has_config(session):
        write_config(session, read_seed())
    return build_state(read_config(session))


def reset_to_seed(session: Session) -> SimulationState:
    """重置：丟掉所有自訂設定，回到 seed.json 的家庭。"""
    write_config(session, read_seed())
    return build_state(read_config(session))


# ---- 單筆同步：引擎改完之後，把同一份變更寫回資料庫 ----


def save_household(session: Session, household: Household) -> None:
    """儲存容量與室外曲線（起始時間不變）。"""
    row = session.get(HouseholdRow, 1) or HouseholdRow(capacity_kw=household.capacity_kw)
    row.capacity_kw = household.capacity_kw
    row.outdoor_min_c = household.outdoor_min_c
    row.outdoor_max_c = household.outdoor_max_c
    session.add(row)
    session.commit()


def save_room(session: Session, room: Room) -> None:
    """新增或更新房間。已存在的房間保留原本的起始室溫，不寫入模擬中的即時溫度。"""
    row = session.get(RoomRow, room.id)
    if row is None:
        row = RoomRow(
            id=room.id,
            name=room.name,
            target_temp_c=room.target_temp_c,
            current_temp_c=room.current_temp_c,
            heat_leak_k=room.heat_leak_k,
        )
    else:
        row.name = room.name
        row.target_temp_c = room.target_temp_c
        row.heat_leak_k = room.heat_leak_k
    session.add(row)
    session.commit()


def save_device(session: Session, device: Device) -> None:
    """新增或更新裝置規格（不含檔位、剩餘時間等執行期欄位）。"""
    values = {
        "name": device.name,
        "room_id": device.room_id,
        "device_type": device.device_type,
        "device_class": device.device_class.value,
        "level_power_kw": list(device.level_power_kw),
        "priority": device.priority,
        "interruptible": device.interruptible,
        "run_minutes": device.run_minutes,
        "climate_mode": device.climate_mode.value if device.climate_mode else None,
        "level_rates_c_per_min": list(device.level_rates_c_per_min),
    }
    row = session.get(DeviceRow, device.id)
    if row is None:
        row = DeviceRow(id=device.id, **values)
    else:
        row.sqlmodel_update(values)
    session.add(row)
    session.commit()


def save_resident(session: Session, resident: Resident) -> None:
    """新增或更新住戶。已存在的住戶只改名字，起始位置不跟著模擬移動。"""
    row = session.get(ResidentRow, resident.id)
    if row is None:
        row = ResidentRow(id=resident.id, name=resident.name, location=resident.location)
    else:
        row.name = resident.name
    session.add(row)
    session.commit()


def save_routines(session: Session, resident_id: str, entries: list[RoutineEntry]) -> None:
    """整份取代某位住戶的作息表。"""
    session.exec(delete(RoutineRow).where(RoutineRow.resident_id == resident_id))
    for entry in entries:
        hours, minutes = divmod(entry.minute_of_day, 60)
        session.add(
            RoutineRow(
                resident_id=resident_id,
                time=f"{hours:02d}:{minutes:02d}",
                location=entry.location,
            )
        )
    session.commit()


def delete_room(session: Session, room_id: str) -> None:
    """刪除房間（引擎端已確認房間裡沒有裝置）。"""
    _delete(session, RoomRow, room_id)


def delete_device(session: Session, device_id: str) -> None:
    """刪除裝置。"""
    _delete(session, DeviceRow, device_id)


def delete_resident(session: Session, resident_id: str) -> None:
    """刪除住戶與他的作息表。"""
    session.exec(delete(RoutineRow).where(RoutineRow.resident_id == resident_id))
    _delete(session, ResidentRow, resident_id)


def _delete(session: Session, table: type, row_id: str) -> None:
    row = session.get(table, row_id)
    if row is not None:
        session.delete(row)
        session.commit()
