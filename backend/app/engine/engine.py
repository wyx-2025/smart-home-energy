"""模擬引擎主體：每個 tick 依固定順序推進系統（提案 6.1），並提供住戶與模擬面板的指令。

tick 第 7 步的「廣播」由服務層負責（第 12 步）；引擎只負責更新警告。
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from app.engine.climate import next_room_temp, outdoor_temp
from app.engine.domain import (
    Device,
    DeviceClass,
    DomainError,
    NotFoundError,
    NotificationKind,
    OutdoorMode,
    PriorityHold,
    Resident,
    Room,
    RoutineEntry,
    Schedule,
    Severity,
)
from app.engine.events import EventRecorder, Snapshot, report_allocation, update_warnings
from app.engine.load_manager import (
    Allocation,
    allocate,
    allocate_uncontrolled,
    choose_interruptions,
)
from app.engine.occupancy import VACANCY_GRACE_MINUTES, effectively_occupied
from app.engine.scheduler import Scheduler, Timer, TimerKind, next_daily
from app.engine.state import SimulationState
from app.engine.status import TIMED_CLASSES
from app.engine.thermostat import update_thermostat

TimerHandler = Callable[[Timer], None]


@dataclass
class ClockSettings:
    """時鐘的執行設定。真正的「每秒跑幾個 tick」由服務層的時鐘執行器負責。"""

    paused: bool = True  # 預設暫停，讓 TA 可以逐步執行
    speed: float = 1.0  # 每秒真實時間要跑幾個模擬分鐘


@dataclass
class RequestResult:
    """住戶請求的結果，API 層會把它轉成回應。"""

    device_id: str
    accepted: bool  # 是否照請求的檔位運轉（排隊、被降檔都算 False）
    granted_level: int
    queued: bool = False  # deferrable 是否進了延後佇列
    refused: bool = False  # on-demand 是否被拒絕
    breaker_tripped: bool = False  # 控制器關閉時，這個請求造成超載、總開關跳脫（提案 6.10）


class Engine:
    """包住 SimulationState，提供 tick() 與各種指令。"""

    def __init__(self, state: SimulationState) -> None:
        self.state = state
        self.clock = ClockSettings()
        self.scheduler = Scheduler()
        self.last_allocation: Allocation | None = None
        self.events = EventRecorder(state)
        # 每種計時器由哪個函式處理
        self.handlers: dict[TimerKind, TimerHandler] = {
            TimerKind.ROUTINE_MOVE: self._on_routine_move,
            TimerKind.RUN_COMPLETE: self._on_run_complete,
            TimerKind.VACANCY_EXPIRY: self._on_vacancy_expiry,
            TimerKind.HOLD_START: self._on_hold_start,
            TimerKind.HOLD_END: self._on_hold_end,
            TimerKind.SCHEDULED_START: self._on_scheduled_start,
        }
        self._schedule_counter = 0  # 產生排程 id 用
        self._schedule_routines()
        self.state.outdoor_temp_c = outdoor_temp(state.household, state.minute)
        self._update_thermostats()
        self.reallocate()  # 讓基本負載一開始就有電

    # ---------------------------------------------------------- 時間推進

    def tick(self) -> list[Timer]:
        """推進一個模擬分鐘，回傳這個 tick 觸發的計時器（依觸發順序）。"""
        before = Snapshot.take(self.state)  # 本 tick 開始前的狀態，用來記錄變化
        # 1. 時鐘前進一分鐘
        self.state.minute += 1
        self._count_down_runs()
        # 2. 觸發到期的計時器
        fired = self.scheduler.pop_due(self.state.minute)
        for timer in fired:
            handler = self.handlers.get(timer.kind)
            if handler is not None:
                handler(timer)
        # 3. 更新室外溫度
        self.state.outdoor_temp_c = outdoor_temp(self.state.household, self.state.minute)
        # 4. 用「上一次分配」的批准檔位更新室溫
        self._update_room_temps()
        # 5. 重新計算恆溫器需求
        self._update_thermostats()
        # 6. 執行負載管理器（7. 更新警告也在 reallocate() 最後完成）
        # 沒有計時器觸發 = 只是溫度變化：冷暖氣降檔只記錄、不通知（規格 3.9）
        self.reallocate(
            cause=self._describe_timers(fired), before=before, notify_climate=bool(fired)
        )
        return fired

    def step(self, ticks: int = 1) -> list[Timer]:
        """連續執行 ticks 個 tick（模擬面板的「前進 N 分鐘」），回傳全部觸發的計時器。"""
        if ticks < 1:
            raise ValueError("ticks 必須至少為 1")
        fired: list[Timer] = []
        for _ in range(ticks):
            fired.extend(self.tick())
        return fired

    # ---------------------------------------------------------- 氣候

    def _update_room_temps(self) -> None:
        """所有房間同時算出新溫度後再一起寫入，避免先算的房間影響後算的。"""
        new_temps = {
            room.id: next_room_temp(
                room, self.state.outdoor_temp_c, self.state.devices_in_room(room.id)
            )
            for room in self.state.rooms.values()
        }
        for room_id, temp in new_temps.items():
            self.state.rooms[room_id].current_temp_c = temp

    def _update_thermostats(self) -> None:
        """每台舒適型裝置依所在房間的室溫更新 desired_level。"""
        for device in self.state.devices.values():
            if device.device_class is DeviceClass.COMFORT:
                update_thermostat(
                    device, self.state.rooms[device.room_id], self.state.outdoor_temp_c
                )

    def set_outdoor_manual(self, temp_c: float) -> None:
        """模擬面板：釘選室外溫度，直到恢復曲線模式（提案 6.6）。"""
        household = self.state.household
        household.outdoor_mode = OutdoorMode.MANUAL
        household.outdoor_manual_c = temp_c
        self.state.outdoor_temp_c = temp_c

    def resume_outdoor_profile(self) -> None:
        """模擬面板：恢復每日曲線。"""
        household = self.state.household
        household.outdoor_mode = OutdoorMode.PROFILE
        household.outdoor_manual_c = None
        self.state.outdoor_temp_c = outdoor_temp(household, self.state.minute)

    # ---------------------------------------------------------- 負載管理

    def occupied_rooms(self) -> set[str]:
        """有效佔用的房間（有人、寬限中、或優先保留生效中）。"""
        return effectively_occupied(self.state)

    def reallocate(
        self,
        cause: str = "conditions changed",
        before: Snapshot | None = None,
        *,
        notify_climate: bool = True,
    ) -> Allocation:
        """重新分配電力並套用結果。

        cause：觸發這次分配的原因，用在通知與決策紀錄裡（例如「Sam moved to Study」）。
        before：比較用的「變動前」快照；沒給就用現在的狀態。
        notify_climate：冷暖氣被降檔時是否發通知（只因溫度變化而重新分配時為 False）。
        """
        state = self.state
        before = before or Snapshot.take(state)
        if state.household.controller_enabled:
            # 先處理「容量低於已承諾負載」的中斷（提案 6.9），再從零分配
            interrupted = choose_interruptions(state)
            for d_id in interrupted:
                self._interrupt(d_id)
                self._notify_interrupted(d_id)
            result = allocate(state, self.occupied_rooms())
            result.interrupted = interrupted
        else:
            result = allocate_uncontrolled(state)
            if result.breaker_tripped:
                self._trip_breaker()

        for d_id, level in result.granted.items():
            state.devices[d_id].granted_level = level
        for d_id in result.started:
            self._start_run(d_id)
        if state.household.controller_enabled:
            report_allocation(
                state, self.events, before, result, cause, notify_climate=notify_climate
            )
        for d_id in result.refused:
            # 被拒絕是「事件」不是狀態：裝置回到 Off（提案 6.2）
            state.devices[d_id].desired_level = 0
        state.pending_requests.clear()
        update_warnings(state, self.events, result)
        self.last_allocation = result
        return result

    def _notify_interrupted(self, device_id: str) -> None:
        device = self.state.devices[device_id]
        capacity = self.state.household.capacity_kw
        self.events.notify(
            NotificationKind.INTERRUPTED,
            f"{device.name} interrupted: capacity {capacity:.2f} kW is below the committed load.",
            [device_id],
        )

    def _describe_timers(self, fired: list[Timer]) -> str:
        """把本 tick 觸發的計時器轉成一句原因說明。"""
        if not fired:
            return "temperature or time changed"
        return ", ".join(f"{t.kind.value} ({t.target})" for t in fired)

    def _start_run(self, device_id: str) -> None:
        """deferrable / on-demand 開始運轉：記錄開始時間、剩餘時間、排完成計時器。"""
        device = self.state.devices[device_id]
        if device_id in self.state.deferred_queue:
            self.state.deferred_queue.remove(device_id)
        if device_id in self.state.run_now_orders:
            self.state.run_now_orders.remove(device_id)
        device.started_at = self.state.minute
        # 被中斷過的 deferrable 從剩餘時間繼續跑；全新的運轉從完整時長開始
        if device.remaining_minutes is None:
            device.remaining_minutes = device.run_minutes
        self.scheduler.add(
            self.state.minute + device.remaining_minutes, TimerKind.RUN_COMPLETE, device_id
        )

    def _interrupt(self, device_id: str) -> None:
        """中斷運轉中的裝置（提案 6.9）。

        deferrable：保留剩餘時間，回到佇列最前面。on-demand：直接回到 Off。
        """
        device = self.state.devices[device_id]
        self.scheduler.cancel(TimerKind.RUN_COMPLETE, device_id)
        device.granted_level = 0
        device.started_at = None
        if device.device_class is DeviceClass.DEFERRABLE:
            self.state.deferred_queue.insert(0, device_id)
            self.state.queued_since[device_id] = self.state.minute
        else:
            device.desired_level = 0
            device.remaining_minutes = None

    def _count_down_runs(self) -> None:
        """運轉中的 deferrable / on-demand 剩餘時間減一分鐘（顯示與中斷時使用）。"""
        for device in self.state.devices.values():
            if device.remaining_minutes is not None and device.granted_level > 0:
                device.remaining_minutes -= 1

    # ---------------------------------------------------------- 住戶指令

    def request_level(self, device_id: str, level: int) -> RequestResult:
        """住戶開關裝置或調整檔位。請求不會直接生效，而是交給負載管理器（提案 3）。"""
        before = Snapshot.take(self.state)
        self._apply_request(device_id, level)
        device = self.state.devices[device_id]
        result = self.reallocate(cause=f"{device.name} requested level {level}", before=before)
        return RequestResult(
            device_id=device_id,
            accepted=device.desired_level > 0 and device.granted_level == device.desired_level,
            granted_level=device.granted_level,
            queued=device_id in self.state.deferred_queue,
            refused=device_id in result.refused,
            breaker_tripped=result.breaker_tripped,
        )

    def _apply_request(self, device_id: str, level: int) -> None:
        """驗證請求並更新 desired / 佇列，但不重新分配（排程啟動在 tick 中也會用到）。"""
        device = self.state.devices.get(device_id)
        if device is None:
            raise NotFoundError(f"找不到裝置 {device_id}")
        if device.faulted:
            raise DomainError(f"{device.name} 故障中，不接受請求")
        if device.device_class is DeviceClass.ESSENTIAL:
            raise DomainError(f"{device.name} 是基本負載，永遠開著")
        if self.state.household.breaker_tripped:
            raise DomainError("總開關已跳脫，全屋斷電；請先到模擬面板重設總開關")
        device.power_at(level)  # 檢查檔位存在，不存在會拋出 DomainError

        if device.device_class is DeviceClass.COMFORT:
            # 舒適型只有「開 / 關恆溫器控制」；實際想要幾檔由恆溫器依室溫決定
            device.enabled = level > 0
            update_thermostat(device, self.state.rooms[device.room_id], self.state.outdoor_temp_c)
        elif level == 0:
            self._stop_timed(device_id)
        elif device.desired_level > 0:
            pass  # 已經在運轉或排隊中，重複的請求忽略
        elif device.device_class is DeviceClass.ON_DEMAND:
            device.desired_level = level
            self.state.pending_requests.append(device_id)
        else:  # DEFERRABLE：先排進佇列尾端，再由負載管理器決定能否馬上啟動（提案 6.4）
            device.desired_level = level
            self.state.deferred_queue.append(device_id)
            self.state.queued_since[device_id] = self.state.minute

    def _require_queued(self, device_id: str) -> None:
        """佇列指令只能用在正在排隊的裝置上，否則拋出錯誤（提案 6.9 Invalid input）。"""
        if device_id not in self.state.deferred_queue:
            name = (
                self.state.devices[device_id].name if device_id in self.state.devices else device_id
            )
            raise DomainError(f"{name} 不在延後佇列中")

    def move_to_front(self, device_id: str) -> None:
        """把佇列中的裝置移到最前面（提案 6.4）。"""
        self._require_queued(device_id)
        self.state.deferred_queue.remove(device_id)
        self.state.deferred_queue.insert(0, device_id)
        self.reallocate()

    def run_now(self, device_id: str) -> bool:
        """下令佇列中的裝置立即執行，回傳是否真的啟動了。

        放不下時繼續排隊，但指令會保留，等容量足夠時優先啟動（提案 6.3 步驟 5）。
        """
        self._require_queued(device_id)
        if device_id not in self.state.run_now_orders:
            self.state.run_now_orders.append(device_id)
        result = self.reallocate()
        return device_id in result.started

    def cancel_queued(self, device_id: str) -> None:
        """把裝置從佇列移除並關閉（提案 6.4 cancelled）。"""
        self._require_queued(device_id)
        self._stop_timed(device_id)
        self.reallocate()

    def _stop_timed(self, device_id: str) -> None:
        """住戶關掉 / 取消 deferrable 或 on-demand：離開佇列、取消完成計時器。"""
        device = self.state.devices[device_id]
        for queue in (self.state.deferred_queue, self.state.run_now_orders):
            if device_id in queue:
                queue.remove(device_id)
        self.scheduler.cancel(TimerKind.RUN_COMPLETE, device_id)
        device.desired_level = 0
        device.remaining_minutes = None
        device.started_at = None

    # ---------------------------------------------------------- 故障（提案 6.9）

    def inject_fault(self, device_id: str) -> None:
        """模擬面板：讓裝置故障。故障裝置不耗電、不接受請求，並觸發重新分配。"""
        device = self._get_device(device_id)
        if device.faulted:
            raise DomainError(f"{device.name} 已經是故障狀態")
        freed = device.granted_power_kw
        self._turn_off(device_id)  # 運轉中失去剩餘時間、排隊中離開佇列
        device.faulted = True
        self.events.notify(
            NotificationKind.FAULTED,
            f"{device.name} faulted: {freed:.2f} kW released and redistributed.",
            [device_id],
        )
        self.reallocate(cause=f"{device.name} faulted")

    def repair_fault(self, device_id: str) -> None:
        """模擬面板：修復裝置，修好後回到 Off。"""
        device = self._get_device(device_id)
        if not device.faulted:
            raise DomainError(f"{device.name} 沒有故障")
        device.faulted = False
        self._turn_off(device_id)
        self.events.notify(
            NotificationKind.REPAIRED,
            f"{device.name} repaired and turned off.",
            [device_id],
            Severity.INFO,
        )
        self.reallocate(cause=f"{device.name} repaired")

    def _get_device(self, device_id: str) -> Device:
        """用 id 找裝置，找不到就拋出 NotFoundError。"""
        device = self.state.devices.get(device_id)
        if device is None:
            raise NotFoundError(f"找不到裝置 {device_id}")
        return device

    def _turn_off(self, device_id: str) -> None:
        """把裝置完全關掉：離開佇列與請求、取消運轉、關閉恆溫器控制（基本負載除外）。"""
        device = self.state.devices[device_id]
        if device_id in self.state.pending_requests:
            self.state.pending_requests.remove(device_id)
        self._stop_timed(device_id)
        device.granted_level = 0
        device.enabled = False
        device.thermostat_on = False
        if device.device_class is DeviceClass.ESSENTIAL:
            device.desired_level = device.max_level

    # ---------------------------------------------------------- 模擬面板：容量與控制器

    def set_capacity(self, capacity_kw: float) -> None:
        """調整家庭總容量（提案 6.9：容量 ≤ 0 要拒絕）。"""
        self._check_capacity(capacity_kw)
        self.state.household.capacity_kw = capacity_kw
        self.reallocate(cause=f"capacity changed to {capacity_kw:.2f} kW")

    @staticmethod
    def _check_capacity(capacity_kw: float) -> None:
        if capacity_kw <= 0:
            raise DomainError("家庭容量必須大於 0 kW")

    def update_household(self, capacity_kw: float, min_c: float, max_c: float) -> None:
        """設定頁：一次修改容量與室外曲線。任何一項不合法就整個拒絕，狀態完全不變。"""
        self._check_capacity(capacity_kw)  # 先檢查，避免曲線已改、容量才被拒絕
        self.set_outdoor_profile(min_c, max_c)  # 不合法時會自己還原並拋出錯誤
        self.set_capacity(capacity_kw)

    def set_controller_enabled(self, enabled: bool) -> None:
        """開關控制器（提案 6.10）。關閉時所有請求無條件批准，超載就跳脫總開關。"""
        self.state.household.controller_enabled = enabled
        self.events.log(
            "controller_on" if enabled else "controller_off", "household", "simulation panel"
        )
        self.reallocate(cause="controller " + ("enabled" if enabled else "disabled"))

    def reset_breaker(self) -> None:
        """重設總開關：基本負載恢復，其他裝置全部回到 Off（提案 6.10）。"""
        if not self.state.household.breaker_tripped:
            raise DomainError("總開關沒有跳脫")
        self.state.household.breaker_tripped = False
        for device_id in self.state.devices:
            self._turn_off(device_id)
        self.events.log("breaker_reset", "household", "simulation panel")
        self.reallocate(cause="breaker reset")

    def _trip_breaker(self) -> None:
        """超載跳脫：全部斷電，停止所有運轉計時，並發出嚴重通知。"""
        household = self.state.household
        demand = self.state.total_desired_kw()
        household.breaker_tripped = True
        # 全屋斷電：所有運轉中、排隊中的請求都失效，非基本負載回到 Off；
        # 基本負載保持「想要開」，重設總開關後就會恢復（提案 6.10）
        for device_id in self.state.devices:
            self._turn_off(device_id)
        self.events.notify(
            NotificationKind.BREAKER_TRIPPED,
            f"Main breaker tripped: demand {demand:.2f} kW exceeded capacity "
            f"{household.capacity_kw:.2f} kW with the controller disabled.",
            ["household"],
            Severity.CRITICAL,
        )

    # ---------------------------------------------------------- 住戶位置與佔用

    def move_resident(self, resident_id: str, location: str | None) -> None:
        """手動移動住戶（模擬面板）。location = 房間 id 或 None（出門）。

        手動移動只覆蓋到該住戶的下一筆作息：下一筆作息到時，仍會照作息移動（提案 6.7）。
        """
        if resident_id not in self.state.residents:
            raise NotFoundError(f"找不到住戶 {resident_id}")
        if location is not None and location not in self.state.rooms:
            raise NotFoundError(f"找不到房間 {location}")
        self._move_resident(resident_id, location)
        name = self.state.residents[resident_id].name
        where = self.state.rooms[location].name if location else "away"
        self.reallocate(cause=f"{name} moved to {where}")

    def _move_resident(self, resident_id: str, location: str | None) -> None:
        """移動住戶並處理寬限計時：離開的房間若變空就開始 5 分鐘寬限，進入的房間取消寬限。"""
        resident = self.state.residents[resident_id]
        old = resident.location
        if old == location:
            return
        resident.location = location
        if old is not None and not self.state.residents_in_room(old):
            self._start_vacancy_grace(old)
        if location is not None and location in self.state.vacating_until:
            del self.state.vacating_until[location]
            self.scheduler.cancel(TimerKind.VACANCY_EXPIRY, location)

    def _start_vacancy_grace(self, room_id: str) -> None:
        """房間開始 Vacating：寬限到期時排一個計時器。"""
        until = self.state.minute + VACANCY_GRACE_MINUTES
        self.state.vacating_until[room_id] = until
        self.scheduler.cancel(TimerKind.VACANCY_EXPIRY, room_id)
        self.scheduler.add(until, TimerKind.VACANCY_EXPIRY, room_id)

    # ---------------------------------------------------------- 優先保留

    def set_hold(self, room_id: str, end_minute: int, start_minute: int | None = None) -> None:
        """設定房間優先保留；每房最多一個，新的會取代舊的（提案 6.7）。"""
        if room_id not in self.state.rooms:
            raise NotFoundError(f"找不到房間 {room_id}")
        hold = PriorityHold(room_id=room_id, end_minute=end_minute, start_minute=start_minute)
        hold.validate(self.state.minute)
        if room_id in self.state.holds:
            # 被取代的保留視為「現在結束」：新保留還沒生效、房間又沒人時要進入寬限（提案 6.7）
            self._end_hold(room_id, start_grace=not hold.is_active(self.state.minute))
        self.state.holds[room_id] = hold
        if start_minute is not None and start_minute > self.state.minute:
            self.scheduler.add(start_minute, TimerKind.HOLD_START, room_id)
        self.scheduler.add(end_minute, TimerKind.HOLD_END, room_id)
        self.reallocate()

    def cancel_hold(self, room_id: str) -> None:
        """取消優先保留，立即結束（提案 6.7）。"""
        if room_id not in self.state.holds:
            raise DomainError(f"房間 {room_id} 沒有優先保留")
        self._end_hold(room_id)
        self.reallocate()

    def _clear_hold_timers(self, room_id: str) -> None:
        self.scheduler.cancel(TimerKind.HOLD_START, room_id)
        self.scheduler.cancel(TimerKind.HOLD_END, room_id)

    def _end_hold(self, room_id: str, *, start_grace: bool = True) -> None:
        """結束保留；房間如果沒人，就從現在開始 5 分鐘寬限。

        start_grace=False：保留被一個「立即生效」的新保留取代，房間持續視為有人，不需要寬限。
        """
        hold = self.state.holds.pop(room_id)
        self._clear_hold_timers(room_id)
        was_active = hold.start_minute is None or hold.start_minute <= self.state.minute
        if start_grace and was_active and not self.state.residents_in_room(room_id):
            self._start_vacancy_grace(room_id)

    # ---------------------------------------------------------- 排程啟動

    def add_schedule(self, device_id: str, start_minute: int, level: int = 1) -> Schedule:
        """排程在指定模擬分鐘啟動裝置，啟動時與手動請求走同樣的容量檢查（提案 3）。"""
        device = self.state.devices.get(device_id)
        if device is None:
            raise NotFoundError(f"找不到裝置 {device_id}")
        if device.device_class is DeviceClass.ESSENTIAL:
            raise DomainError(f"{device.name} 是基本負載，不能排程")
        if start_minute <= self.state.minute:
            raise DomainError("排程時間必須在現在之後")
        device.power_at(level)
        self._schedule_counter += 1
        schedule = Schedule(f"sch{self._schedule_counter}", device_id, start_minute, level)
        self.state.schedules[schedule.id] = schedule
        self.scheduler.add(start_minute, TimerKind.SCHEDULED_START, schedule.id)
        return schedule

    def remove_schedule(self, schedule_id: str) -> None:
        """刪除尚未觸發的排程。"""
        if self.state.schedules.pop(schedule_id, None) is None:
            raise NotFoundError(f"找不到排程 {schedule_id}")
        self.scheduler.cancel(TimerKind.SCHEDULED_START, schedule_id)

    # ---------------------------------------------------------- 設定變更（提案 3、6.9）

    def set_outdoor_profile(self, min_c: float, max_c: float) -> None:
        """修改每日室外曲線的最低 / 最高溫。釘選模式下要恢復曲線後才會用到。"""
        household = self.state.household
        old = (household.outdoor_min_c, household.outdoor_max_c)
        household.outdoor_min_c, household.outdoor_max_c = min_c, max_c
        try:
            household.validate()
        except DomainError:
            household.outdoor_min_c, household.outdoor_max_c = old
            raise
        self.state.outdoor_temp_c = outdoor_temp(household, self.state.minute)

    def upsert_room(
        self,
        room_id: str,
        name: str,
        target_temp_c: float,
        heat_leak_k: float = 0.02,
        current_temp_c: float | None = None,
    ) -> Room:
        """新增或修改房間。新房間沒給室溫時，從目前室外溫度開始。"""
        existing = self.state.rooms.get(room_id)
        if current_temp_c is None:
            current_temp_c = existing.current_temp_c if existing else self.state.outdoor_temp_c
        room = Room(room_id, name, target_temp_c, current_temp_c, heat_leak_k)
        room.validate()  # 目標溫度 16–30 °C（提案 6.9 Invalid input）
        self.state.rooms[room_id] = room
        self._update_thermostats()  # 目標溫度改變會影響恆溫器需求
        self.reallocate(cause=f"{name} settings changed")
        return room

    def delete_room(self, room_id: str) -> None:
        """刪除房間；房間裡還有裝置或住戶就拒絕（提案 6.9）。"""
        room = self._get_room(room_id)
        if self.state.devices_in_room(room_id):
            raise DomainError(f"{room.name} 裡還有裝置，不能刪除")
        if self.state.residents_in_room(room_id):
            raise DomainError(f"{room.name} 裡還有住戶，不能刪除")
        if any(entry.location == room_id for entry in self.state.routines):
            raise DomainError(f"還有作息會移動到 {room.name}，請先修改作息")
        if room_id in self.state.holds:
            self._clear_hold_timers(room_id)
            del self.state.holds[room_id]
        self.state.vacating_until.pop(room_id, None)
        self.scheduler.cancel(TimerKind.VACANCY_EXPIRY, room_id)
        del self.state.rooms[room_id]
        self.reallocate(cause=f"{room.name} deleted")

    def upsert_device(self, device: Device) -> Device:
        """新增或修改裝置規格。修改時保留執行期狀態，新的功率在這次分配就生效（提案 6.9）。"""
        device.validate()
        self._get_room(device.room_id)
        if device.device_class is DeviceClass.COMFORT:
            for other in self.state.devices_in_room(device.room_id):
                if other.id != device.id and other.climate_mode is device.climate_mode:
                    raise DomainError(f"這個房間已經有一台{device.climate_mode.value}裝置")
        old = self.state.devices.get(device.id)
        if old is not None:
            if old.device_class is not device.device_class or old.room_id != device.room_id:
                self._turn_off(device.id)  # 類別或房間改變：從 Off 重新開始比較單純
                device.faulted = old.faulted
            else:
                self._copy_runtime(old, device)
        if device.device_class is DeviceClass.ESSENTIAL:
            device.desired_level = device.max_level
        self.state.devices[device.id] = device
        self._update_thermostats()
        self.reallocate(cause=f"{device.name} settings changed")
        return device

    def _copy_runtime(self, old: Device, new: Device) -> None:
        """把舊裝置的執行期欄位搬到新設定上，檔位超過新的最高檔就降到最高檔。"""
        new.enabled = old.enabled
        new.thermostat_on = old.thermostat_on
        new.desired_level = min(old.desired_level, new.max_level)
        new.granted_level = min(old.granted_level, new.max_level)
        new.remaining_minutes = old.remaining_minutes
        new.started_at = old.started_at
        new.faulted = old.faulted

    def delete_device(self, device_id: str) -> None:
        """刪除裝置：離開佇列、取消排程，釋放的電重新分配（提案 6.9）。"""
        device = self._get_device(device_id)
        self._turn_off(device_id)
        for schedule_id in [
            s.id for s in self.state.schedules.values() if s.device_id == device_id
        ]:
            self.remove_schedule(schedule_id)
        del self.state.devices[device_id]
        self.reallocate(cause=f"{device.name} deleted")

    def upsert_resident(self, resident_id: str, name: str, location: str | None = None) -> None:
        """新增住戶（放在 location），或修改既有住戶的名字（位置用 move_resident 改）。"""
        resident = self.state.residents.get(resident_id)
        if resident is not None:
            resident.name = name
            return
        if location is not None:
            self._get_room(location)
        self.state.residents[resident_id] = Resident(resident_id, name)
        self._move_resident(resident_id, location)
        self.reallocate(cause=f"{name} added")

    def delete_resident(self, resident_id: str) -> None:
        """刪除住戶與他的作息；他離開的房間會進入寬限。"""
        resident = self._get_resident(resident_id)
        self._move_resident(resident_id, None)
        del self.state.residents[resident_id]
        self._replace_routines([e for e in self.state.routines if e.resident_id != resident_id])
        self.reallocate(cause=f"{resident.name} removed")

    def set_routine(self, resident_id: str, entries: list[RoutineEntry]) -> None:
        """整份取代某位住戶的作息表（提案 3）。"""
        self._get_resident(resident_id)
        for entry in entries:
            entry.validate()
            if entry.resident_id != resident_id:
                raise DomainError("作息的住戶 id 不一致")
            if entry.location is not None:
                self._get_room(entry.location)
        others = [e for e in self.state.routines if e.resident_id != resident_id]
        self._replace_routines(others + entries)

    def _replace_routines(self, routines: list[RoutineEntry]) -> None:
        """換掉整份作息表並重排計時器（計時器用作息的索引，所以要全部重排）。"""
        for resident_id in {e.resident_id for e in self.state.routines}:
            self.scheduler.cancel(TimerKind.ROUTINE_MOVE, resident_id)
        self.state.routines = routines
        self._schedule_routines()

    def _get_room(self, room_id: str) -> Room:
        room = self.state.rooms.get(room_id)
        if room is None:
            raise NotFoundError(f"找不到房間 {room_id}")
        return room

    def _get_resident(self, resident_id: str) -> Resident:
        resident = self.state.residents.get(resident_id)
        if resident is None:
            raise NotFoundError(f"找不到住戶 {resident_id}")
        return resident

    # ---------------------------------------------------------- 計時器處理

    def _schedule_routines(self) -> None:
        """為每一筆作息排下一次發生的時間。"""
        for index, entry in enumerate(self.state.routines):
            self.scheduler.add(
                next_daily(self.state.minute, entry.minute_of_day),
                TimerKind.ROUTINE_MOVE,
                entry.resident_id,
                {"routine_index": index},
            )

    def _on_routine_move(self, timer: Timer) -> None:
        """住戶依作息移動，並把同一筆作息排到隔天同一時間。"""
        entry = self.state.routines[timer.payload["routine_index"]]
        self._move_resident(entry.resident_id, entry.location)
        self.scheduler.add(
            next_daily(self.state.minute, entry.minute_of_day),
            TimerKind.ROUTINE_MOVE,
            entry.resident_id,
            timer.payload,
        )

    def _on_run_complete(self, timer: Timer) -> None:
        """運轉跑完：回到 Off（提案 6.2），釋放的電在本 tick 第 6 步重新分配。"""
        device = self.state.devices[timer.target]
        if device.device_class in TIMED_CLASSES:
            device.desired_level = 0
            device.granted_level = 0
            device.remaining_minutes = None
            device.started_at = None

    def _on_vacancy_expiry(self, timer: Timer) -> None:
        """寬限到期：房間從 Vacating 變成 Vacant（佔用只影響分配順序，不直接關冷氣）。"""
        until = self.state.vacating_until.get(timer.target)
        if until is not None and until <= self.state.minute:
            del self.state.vacating_until[timer.target]

    def _on_hold_start(self, timer: Timer) -> None:
        """保留開始：房間從這一分鐘起視為有人，本 tick 第 6 步會重新分配。"""

    def _on_hold_end(self, timer: Timer) -> None:
        """保留結束：移除保留，空房則進入寬限。"""
        if timer.target in self.state.holds:
            self._end_hold(timer.target)

    def _on_scheduled_start(self, timer: Timer) -> None:
        """排程時間到：像住戶按下開關一樣送出請求；裝置故障或請求不合法就略過。"""
        schedule = self.state.schedules.pop(timer.target, None)
        if schedule is None:
            return
        try:
            self._apply_request(schedule.device_id, schedule.level)
        except DomainError:
            device = self.state.devices[schedule.device_id]
            self.events.notify(
                NotificationKind.SCHEDULE_SKIPPED,
                f"Scheduled start of {device.name} skipped: {self._skip_reason(device)}.",
                [schedule.device_id],
            )

    def _skip_reason(self, device: Device) -> str:
        """排程略過的原因（英文，和其他通知同一種語言；提案 6.8 通知要寫出原因）。"""
        if device.faulted:
            return "the device is faulted"
        if self.state.household.breaker_tripped:
            return "the main breaker is tripped"
        return "the request is no longer valid"
