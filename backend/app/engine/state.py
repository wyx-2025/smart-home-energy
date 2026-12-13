"""SimulationState：整個系統在某一刻的完整狀態。

設定（房間、裝置、住戶……）與執行期資料（時間、佇列、紀錄）都放在這一個物件裡，
所以「快照」就是把它轉成 JSON，「重設」就是換一個新的 SimulationState。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.engine.domain import (
    MINUTES_PER_DAY,
    ClimateMode,
    Device,
    DeviceClass,
    DomainError,
    Household,
    LogEntry,
    Notification,
    PriorityHold,
    Resident,
    Room,
    RoutineEntry,
    Schedule,
)


def format_clock(minute: int) -> str:
    """把模擬分鐘轉成 'Day 1 08:00' 這種顯示格式。"""
    day, minute_of_day = divmod(minute, MINUTES_PER_DAY)
    hours, minutes = divmod(minute_of_day, 60)
    return f"Day {day + 1} {hours:02d}:{minutes:02d}"


@dataclass
class SimulationState:
    """整個模擬的狀態。dict 的 key 都是各物件的 id，方便用 id 直接查找。"""

    minute: int  # 目前的模擬分鐘
    household: Household
    rooms: dict[str, Room] = field(default_factory=dict)
    devices: dict[str, Device] = field(default_factory=dict)
    residents: dict[str, Resident] = field(default_factory=dict)
    routines: list[RoutineEntry] = field(default_factory=list)
    holds: dict[str, PriorityHold] = field(default_factory=dict)  # key = room_id，每房最多一個
    schedules: dict[str, Schedule] = field(default_factory=dict)

    # ---- 執行期資料 ----
    outdoor_temp_c: float = 0.0  # 目前室外溫度，每個 tick 更新
    deferred_queue: list[str] = field(default_factory=list)  # 延後佇列，存 device id，前面先跑
    queued_since: dict[str, int] = field(default_factory=dict)  # id → 加入佇列的分鐘（6.4）
    run_now_orders: list[str] = field(default_factory=list)  # 「立即執行」指令，依下令順序
    pending_requests: list[str] = field(default_factory=list)  # 尚未處理的 on-demand 啟動請求
    vacating_until: dict[str, int] = field(default_factory=dict)  # room_id → 寬限結束分鐘
    log: list[LogEntry] = field(default_factory=list)  # 決策紀錄
    notifications: list[Notification] = field(default_factory=list)  # 一次性通知
    active_warnings: dict[str, int] = field(default_factory=dict)  # 警告種類 → 開始的分鐘

    # ---------------------------------------------------------- 查詢輔助

    @property
    def clock_text(self) -> str:
        """目前時間的顯示字串。"""
        return format_clock(self.minute)

    def devices_in_room(self, room_id: str) -> list[Device]:
        """某房間裡的所有裝置，依 id 排序（保持結果固定）。"""
        return sorted(
            (d for d in self.devices.values() if d.room_id == room_id), key=lambda d: d.id
        )

    def residents_in_room(self, room_id: str) -> list[Resident]:
        """目前在某房間裡的住戶。"""
        return [r for r in self.residents.values() if r.location == room_id]

    def total_granted_kw(self) -> float:
        """所有裝置目前實際耗電的總和 Σg（kW）。"""
        return sum(d.granted_power_kw for d in self.devices.values())

    def total_desired_kw(self) -> float:
        """如果每台都拿到想要的檔位，總需求是多少（kW）。"""
        return sum(d.desired_power_kw for d in self.devices.values())

    # ---------------------------------------------------------- 驗證

    def validate(self) -> None:
        """檢查每個物件本身，以及物件之間的關聯（例如裝置所在房間必須存在）。"""
        self.household.validate()
        for room in self.rooms.values():
            room.validate()
        for device in self.devices.values():
            device.validate()
            if device.room_id not in self.rooms:
                raise DomainError(f"裝置 {device.name} 所在的房間 {device.room_id} 不存在")
        for resident in self.residents.values():
            self._check_location(resident.location, f"住戶 {resident.name}")
        for entry in self.routines:
            entry.validate()
            if entry.resident_id not in self.residents:
                raise DomainError(f"作息表裡的住戶 {entry.resident_id} 不存在")
            self._check_location(entry.location, "作息表")
        for schedule in self.schedules.values():
            if schedule.device_id not in self.devices:
                raise DomainError(f"排程裡的裝置 {schedule.device_id} 不存在")
        self._check_climate_devices_per_room()

    def _check_location(self, location: str | None, who: str) -> None:
        """位置必須是存在的房間，或 None（不在家）。"""
        if location is not None and location not in self.rooms:
            raise DomainError(f"{who} 的位置 {location} 不是存在的房間")

    def _check_climate_devices_per_room(self) -> None:
        """每個房間最多一台暖氣、一台冷氣（提案 6.5）。"""
        for room_id in self.rooms:
            modes = [
                d.climate_mode
                for d in self.devices_in_room(room_id)
                if d.device_class is DeviceClass.COMFORT
            ]
            for mode in ClimateMode:
                if modes.count(mode) > 1:
                    raise DomainError(f"房間 {room_id} 最多只能有一台{mode.value}裝置")
