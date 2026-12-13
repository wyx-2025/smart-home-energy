"""API 回應的資料格式：把引擎內部的 dataclass 轉成前端需要的 JSON（提案 3 Live monitoring）。

GET /api/state 與 WebSocket 廣播都使用同一個 StateOut，前端只要處理一種格式。
"""

from __future__ import annotations

from pydantic import BaseModel

from app.engine.domain import (
    ClimateMode,
    DeviceClass,
    DeviceStatus,
    LogEntry,
    Notification,
    NotificationKind,
    OccupancyState,
    OutdoorMode,
    Severity,
)
from app.engine.engine import Engine
from app.engine.occupancy import hold_active, room_occupancy
from app.engine.state import SimulationState, format_clock
from app.engine.status import derive_status

RECENT_NOTIFICATIONS = 20  # 狀態裡附帶最近幾則通知


class ClockOut(BaseModel):
    minute: int  # 模擬分鐘
    text: str  # 例如 "Day 1 18:30"
    paused: bool
    speed: float  # 每秒幾個模擬分鐘


class HouseholdOut(BaseModel):
    capacity_kw: float
    total_power_kw: float  # 目前 Σg
    load_ratio: float  # Σg / C，前端畫負載條用
    outdoor_temp_c: float
    outdoor_mode: OutdoorMode
    outdoor_min_c: float
    outdoor_max_c: float
    outdoor_manual_c: float | None
    controller_enabled: bool
    breaker_tripped: bool


class HoldOut(BaseModel):
    start_minute: int | None
    end_minute: int
    end_text: str
    active: bool


class RoomOut(BaseModel):
    id: str
    name: str
    target_temp_c: float
    current_temp_c: float
    heat_leak_k: float
    occupancy: OccupancyState
    effectively_occupied: bool  # 有人、寬限中或保留生效中
    resident_ids: list[str]
    hold: HoldOut | None


class DeviceOut(BaseModel):
    id: str
    name: str
    room_id: str
    device_type: str
    device_class: DeviceClass
    level_power_kw: list[float]
    priority: int
    interruptible: bool
    run_minutes: int | None
    climate_mode: ClimateMode | None
    level_rates_c_per_min: list[float]
    # 執行期
    status: DeviceStatus
    enabled: bool  # 舒適型：恆溫器控制是否開啟
    desired_level: int
    granted_level: int
    power_kw: float  # 目前耗電
    remaining_minutes: int | None
    queue_position: int | None  # 在延後佇列的第幾位（從 1 開始）
    queued_at_minute: int | None  # 加入佇列的模擬分鐘；不在佇列是 null（提案 6.4 request time）
    queued_at_text: str | None  # 顯示用，例如 "Day 1 18:00"
    waited_minutes: int | None  # 已經等了幾分鐘（提案 6.4 time waited）
    run_now_ordered: bool
    faulted: bool


class RoutineEntryOut(BaseModel):
    time: str
    location: str | None


class ResidentOut(BaseModel):
    id: str
    name: str
    location: str | None
    routine: list[RoutineEntryOut]


class ScheduleOut(BaseModel):
    id: str
    device_id: str
    start_minute: int
    start_text: str
    level: int


class WarningOut(BaseModel):
    kind: str
    since_minute: int


class NotificationOut(BaseModel):
    id: int
    minute: int
    time_text: str
    kind: NotificationKind
    severity: Severity
    message: str
    targets: list[str]


class LogEntryOut(BaseModel):
    minute: int
    time_text: str
    action: str
    target: str
    cause: str
    values: dict[str, float | int | str]


class StateOut(BaseModel):
    """整個系統的即時狀態。"""

    clock: ClockOut
    household: HouseholdOut
    rooms: list[RoomOut]
    devices: list[DeviceOut]
    residents: list[ResidentOut]
    deferred_queue: list[str]
    schedules: list[ScheduleOut]
    warnings: list[WarningOut]
    notifications: list[NotificationOut]  # 最近 RECENT_NOTIFICATIONS 則


class RequestResultOut(BaseModel):
    """住戶請求的結果。"""

    device_id: str
    accepted: bool
    granted_level: int
    queued: bool
    refused: bool
    breaker_tripped: bool  # 這個請求讓總開關跳脫（控制器關閉模式）


class RunNowOut(BaseModel):
    device_id: str
    started: bool  # False = 容量不足，指令保留，等有電時優先啟動


class ScenarioOut(BaseModel):
    name: str
    title: str
    description: str


# ---------------------------------------------------------------- 轉換函式


def _hhmm(minute: int) -> str:
    hours, minutes = divmod(minute % 1440, 60)
    return f"{hours:02d}:{minutes:02d}"


def notification_out(n: Notification) -> NotificationOut:
    return NotificationOut(
        id=n.id,
        minute=n.minute,
        time_text=format_clock(n.minute),
        kind=n.kind,
        severity=n.severity,
        message=n.message,
        targets=list(n.targets),
    )


def log_entry_out(entry: LogEntry) -> LogEntryOut:
    return LogEntryOut(
        minute=entry.minute,
        time_text=format_clock(entry.minute),
        action=entry.action,
        target=entry.target,
        cause=entry.cause,
        values=dict(entry.values),
    )


def state_out(engine: Engine) -> StateOut:
    """把引擎目前的狀態整理成 StateOut。"""
    state = engine.state
    household = state.household
    total = state.total_granted_kw()
    occupied = engine.occupied_rooms()
    queue = state.deferred_queue

    rooms = []
    for room in state.rooms.values():
        hold = state.holds.get(room.id)
        rooms.append(
            RoomOut(
                id=room.id,
                name=room.name,
                target_temp_c=room.target_temp_c,
                current_temp_c=round(room.current_temp_c, 2),
                heat_leak_k=room.heat_leak_k,
                occupancy=room_occupancy(state, room.id),
                effectively_occupied=room.id in occupied,
                resident_ids=[r.id for r in state.residents_in_room(room.id)],
                hold=None
                if hold is None
                else HoldOut(
                    start_minute=hold.start_minute,
                    end_minute=hold.end_minute,
                    end_text=format_clock(hold.end_minute),
                    active=hold_active(state, room.id),
                ),
            )
        )

    devices = [
        DeviceOut(
            id=d.id,
            name=d.name,
            room_id=d.room_id,
            device_type=d.device_type,
            device_class=d.device_class,
            level_power_kw=list(d.level_power_kw),
            priority=d.priority,
            interruptible=d.interruptible,
            run_minutes=d.run_minutes,
            climate_mode=d.climate_mode,
            level_rates_c_per_min=list(d.level_rates_c_per_min),
            status=derive_status(d, queued=d.id in queue),
            enabled=d.enabled,
            desired_level=d.desired_level,
            granted_level=d.granted_level,
            power_kw=d.granted_power_kw,
            remaining_minutes=d.remaining_minutes,
            queue_position=queue.index(d.id) + 1 if d.id in queue else None,
            queued_at_minute=_queued_at(state, d.id),
            queued_at_text=_fmt_opt(_queued_at(state, d.id)),
            waited_minutes=_waited(state, d.id),
            run_now_ordered=d.id in state.run_now_orders,
            faulted=d.faulted,
        )
        for d in state.devices.values()
    ]

    residents = [
        ResidentOut(
            id=r.id,
            name=r.name,
            location=r.location,
            routine=[
                RoutineEntryOut(time=_hhmm(e.minute_of_day), location=e.location)
                for e in sorted(state.routines, key=lambda e: e.minute_of_day)
                if e.resident_id == r.id
            ],
        )
        for r in state.residents.values()
    ]

    return StateOut(
        clock=ClockOut(
            minute=state.minute,
            text=state.clock_text,
            paused=engine.clock.paused,
            speed=engine.clock.speed,
        ),
        household=HouseholdOut(
            capacity_kw=household.capacity_kw,
            total_power_kw=round(total, 3),
            load_ratio=round(total / household.capacity_kw, 3),
            outdoor_temp_c=round(state.outdoor_temp_c, 2),
            outdoor_mode=household.outdoor_mode,
            outdoor_min_c=household.outdoor_min_c,
            outdoor_max_c=household.outdoor_max_c,
            outdoor_manual_c=household.outdoor_manual_c,
            controller_enabled=household.controller_enabled,
            breaker_tripped=household.breaker_tripped,
        ),
        rooms=rooms,
        devices=devices,
        residents=residents,
        deferred_queue=list(queue),
        schedules=[
            ScheduleOut(
                id=s.id,
                device_id=s.device_id,
                start_minute=s.start_minute,
                start_text=format_clock(s.start_minute),
                level=s.level,
            )
            for s in state.schedules.values()
        ],
        warnings=[
            WarningOut(kind=kind, since_minute=since)
            for kind, since in state.active_warnings.items()
        ],
        notifications=[notification_out(n) for n in state.notifications[-RECENT_NOTIFICATIONS:]],
    )


def _queued_at(state: SimulationState, device_id: str) -> int | None:
    """裝置加入延後佇列的分鐘；不在佇列時回傳 None。"""
    if device_id not in state.deferred_queue:
        return None
    return state.queued_since.get(device_id, state.minute)


def _fmt_opt(minute: int | None) -> str | None:
    """分鐘 → 顯示字串；None 保持 None。"""
    return None if minute is None else format_clock(minute)


def _waited(state: SimulationState, device_id: str) -> int | None:
    """在佇列中已等待的分鐘數。"""
    at = _queued_at(state, device_id)
    return None if at is None else state.minute - at
