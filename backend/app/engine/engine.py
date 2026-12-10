"""模擬引擎主體：每個 tick 依固定順序推進系統（提案 6.1），並提供住戶指令。

目前已實作 tick 的第 1–6 步；第 7 步（警告與廣播）會在第 9 步補上。
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from app.engine.climate import next_room_temp, outdoor_temp
from app.engine.domain import DeviceClass, DomainError, OutdoorMode
from app.engine.load_manager import Allocation, allocate, choose_interruptions
from app.engine.scheduler import Scheduler, Timer, TimerKind, next_daily
from app.engine.state import SimulationState
from app.engine.status import TIMED_CLASSES
from app.engine.thermostat import update_thermostat

TimerHandler = Callable[[Timer], None]


@dataclass
class ClockSettings:
    """時鐘的執行設定。真正的「每秒跑幾個 tick」由服務層的時鐘執行器負責（第 12 步）。"""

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


class Engine:
    """包住 SimulationState，提供 tick() 與各種指令。"""

    def __init__(self, state: SimulationState) -> None:
        self.state = state
        self.clock = ClockSettings()
        self.scheduler = Scheduler()
        self.last_allocation: Allocation | None = None
        # 每種計時器由哪個函式處理；之後的步驟會在這裡註冊更多處理函式
        self.handlers: dict[TimerKind, TimerHandler] = {
            TimerKind.ROUTINE_MOVE: self._on_routine_move,
            TimerKind.RUN_COMPLETE: self._on_run_complete,
        }
        self._schedule_routines()
        self.state.outdoor_temp_c = outdoor_temp(state.household, state.minute)
        self._update_thermostats()
        self.reallocate()  # 讓基本負載一開始就有電

    # ---------------------------------------------------------- 時間推進

    def tick(self) -> list[Timer]:
        """推進一個模擬分鐘，回傳這個 tick 觸發的計時器（依觸發順序）。"""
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
        # 6. 執行負載管理器
        self.reallocate()
        # TODO 第 9 步：7. 更新警告並廣播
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
                update_thermostat(device, self.state.rooms[device.room_id])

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
        """有效佔用的房間。目前 = 有住戶在場的房間；寬限與優先保留在第 8 步加入。"""
        return {r.location for r in self.state.residents.values() if r.location is not None}

    def reallocate(self) -> Allocation:
        """重新分配電力並套用結果：更新 granted、啟動新運轉、處理被拒絕的請求。"""
        state = self.state
        # 先處理「容量低於已承諾負載」的中斷（提案 6.9），再從零分配
        interrupted = choose_interruptions(state)
        for d_id in interrupted:
            self._interrupt(d_id)
        result = allocate(state, self.occupied_rooms())
        result.interrupted = interrupted
        for d_id, level in result.granted.items():
            state.devices[d_id].granted_level = level
        for d_id in result.started:
            self._start_run(d_id)
        for d_id in result.refused:
            # 被拒絕是「事件」不是狀態：裝置回到 Off（提案 6.2）
            state.devices[d_id].desired_level = 0
        state.pending_requests.clear()
        self.last_allocation = result
        return result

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
        device = self.state.devices.get(device_id)
        if device is None:
            raise DomainError(f"找不到裝置 {device_id}")
        if device.faulted:
            raise DomainError(f"{device.name} 故障中，不接受請求")
        if device.device_class is DeviceClass.ESSENTIAL:
            raise DomainError(f"{device.name} 是基本負載，永遠開著")
        device.power_at(level)  # 檢查檔位存在，不存在會拋出 DomainError

        if device.device_class is DeviceClass.COMFORT:
            # 舒適型只有「開 / 關恆溫器控制」；實際想要幾檔由恆溫器依室溫決定
            device.enabled = level > 0
            update_thermostat(device, self.state.rooms[device.room_id])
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

        result = self.reallocate()
        return RequestResult(
            device_id=device_id,
            accepted=device.desired_level > 0 and device.granted_level == device.desired_level,
            granted_level=device.granted_level,
            queued=device_id in self.state.deferred_queue,
            refused=device_id in result.refused,
        )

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
        """住戶依作息移動，並把同一筆作息排到隔天同一時間。

        手動移動覆蓋作息、佔用狀態與寬限計時會在第 8 步加入。
        """
        entry = self.state.routines[timer.payload["routine_index"]]
        self.state.residents[entry.resident_id].location = entry.location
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
