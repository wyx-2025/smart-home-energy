"""計時器排程器：在指定的模擬分鐘觸發事件（提案 5.1 Clock and scheduler）。

用 heapq（最小堆積）存放計時器，永遠能以 O(log n) 取出「最早到期」的那一個。
"""

from __future__ import annotations

import heapq
import itertools
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from app.engine.domain import MINUTES_PER_DAY


class TimerKind(Enum):
    """計時器種類。宣告順序 = 同一分鐘內的觸發順序（提案 6.1 第 2 步列出的順序）。"""

    ROUTINE_MOVE = "routine_move"  # 住戶依作息移動
    SCHEDULED_START = "scheduled_start"  # 排程啟動裝置
    HOLD_START = "hold_start"  # 優先保留開始
    HOLD_END = "hold_end"  # 優先保留結束
    VACANCY_EXPIRY = "vacancy_expiry"  # 5 分鐘空房寬限到期
    RUN_COMPLETE = "run_complete"  # deferrable / on-demand 運轉完成

    @property
    def rank(self) -> int:
        """在 enum 中的位置，用來排序同一分鐘的計時器。"""
        return list(TimerKind).index(self)


@dataclass(order=True)
class Timer:
    """一個計時器。排序依 (minute, rank, seq)，確保觸發順序永遠固定。"""

    minute: int  # 到期的模擬分鐘
    rank: int  # 種類的優先順序
    seq: int  # 加入順序，最後的平手判斷
    kind: TimerKind = field(compare=False)
    target: str = field(compare=False)  # 對象 id（住戶、裝置、房間、排程）
    payload: dict[str, Any] = field(default_factory=dict, compare=False)
    cancelled: bool = field(default=False, compare=False)


def next_daily(now: int, minute_of_day: int) -> int:
    """回傳在 now 之後（不含 now）第一次到達每天 minute_of_day 的模擬分鐘。"""
    day_start = now - now % MINUTES_PER_DAY
    candidate = day_start + minute_of_day
    return candidate if candidate > now else candidate + MINUTES_PER_DAY


class Scheduler:
    """依模擬時間排序的計時器集合。"""

    def __init__(self) -> None:
        self._heap: list[Timer] = []
        self._seq = itertools.count()  # 每次 add 都拿下一個號碼

    def add(
        self, minute: int, kind: TimerKind, target: str, payload: dict[str, Any] | None = None
    ) -> Timer:
        """新增計時器並回傳它（之後可以用來取消）。"""
        timer = Timer(minute, kind.rank, next(self._seq), kind, target, payload or {})
        heapq.heappush(self._heap, timer)
        return timer

    def cancel(self, kind: TimerKind, target: str) -> int:
        """取消某種類、某對象的所有計時器，回傳取消的數量。

        採「延遲刪除」：只標記 cancelled，等它被 pop 出來時直接丟掉，避免重建 heap。
        """
        count = 0
        for timer in self._heap:
            if not timer.cancelled and timer.kind is kind and timer.target == target:
                timer.cancelled = True
                count += 1
        return count

    def pop_due(self, now: int) -> list[Timer]:
        """取出所有 minute <= now 且未取消的計時器，依觸發順序排列。"""
        due: list[Timer] = []
        while self._heap and self._heap[0].minute <= now:
            timer = heapq.heappop(self._heap)
            if not timer.cancelled:
                due.append(timer)
        return due

    def pending(self) -> list[Timer]:
        """所有尚未觸發、未取消的計時器（排好序的複本，給除錯與顯示用）。"""
        return sorted(t for t in self._heap if not t.cancelled)

    def __len__(self) -> int:
        return sum(1 for t in self._heap if not t.cancelled)
