"""模擬引擎主體：每個 tick 依固定順序推進系統（提案 6.1）。

目前（第 4 步）只實作第 1、2 步：時鐘前進、觸發到期計時器。
其餘步驟會在之後的 PR 中逐一補上，位置已用 TODO 標出。
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from app.engine.scheduler import Scheduler, Timer, TimerKind, next_daily
from app.engine.state import SimulationState

TimerHandler = Callable[[Timer], None]


@dataclass
class ClockSettings:
    """時鐘的執行設定。真正的「每秒跑幾個 tick」由服務層的時鐘執行器負責（第 12 步）。"""

    paused: bool = True  # 預設暫停，讓 TA 可以逐步執行
    speed: float = 1.0  # 每秒真實時間要跑幾個模擬分鐘


class Engine:
    """包住 SimulationState，提供 tick() 與各種指令。"""

    def __init__(self, state: SimulationState) -> None:
        self.state = state
        self.clock = ClockSettings()
        self.scheduler = Scheduler()
        # 每種計時器由哪個函式處理；之後的步驟會在這裡註冊更多處理函式
        self.handlers: dict[TimerKind, TimerHandler] = {
            TimerKind.ROUTINE_MOVE: self._on_routine_move,
        }
        self._schedule_routines()

    # ---------------------------------------------------------- 時間推進

    def tick(self) -> list[Timer]:
        """推進一個模擬分鐘，回傳這個 tick 觸發的計時器（依觸發順序）。"""
        # 1. 時鐘前進一分鐘
        self.state.minute += 1
        # 2. 觸發到期的計時器
        fired = self.scheduler.pop_due(self.state.minute)
        for timer in fired:
            handler = self.handlers.get(timer.kind)
            if handler is not None:
                handler(timer)
        # TODO 第 7 步：3. 更新室外溫度  4. 更新室溫  5. 恆溫器需求
        # TODO 第 5 步：6. 執行負載管理器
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
