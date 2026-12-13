"""警告、通知與決策紀錄（提案 6.8）。

EventRecorder 負責「寫下發生了什麼」；report_allocation() 比較分配前後的差異，
把每個自動動作寫進決策紀錄，並把冷暖氣被降檔的原因歸到觸發它的事件上（提案 5.2）。
"""

from __future__ import annotations

from dataclasses import dataclass

from app.engine.domain import (
    DeviceClass,
    DeviceStatus,
    LogEntry,
    Notification,
    NotificationKind,
    Severity,
    WarningKind,
)
from app.engine.load_manager import EPSILON, Allocation
from app.engine.state import SimulationState
from app.engine.status import derive_status

HIGH_LOAD_ON = 0.90  # Σg ≥ 0.90C 時開始 High load 警告
HIGH_LOAD_OFF = 0.85  # Σg < 0.85C 時解除（兩個門檻不同，避免警告一直閃爍）


class EventRecorder:
    """把通知與決策紀錄寫進 SimulationState。"""

    def __init__(self, state: SimulationState) -> None:
        self.state = state

    def log(self, action: str, target: str, cause: str, **values: float | int | str) -> None:
        """寫一筆決策紀錄。"""
        self.state.log.append(LogEntry(self.state.minute, action, target, cause, dict(values)))

    def notify(
        self,
        kind: NotificationKind,
        message: str,
        targets: list[str],
        severity: Severity = Severity.WARNING,
    ) -> Notification:
        """發出一則通知，同時寫進決策紀錄（提案：所有通知都要記錄）。"""
        notification = Notification(
            id=len(self.state.notifications) + 1,
            minute=self.state.minute,
            kind=kind,
            severity=severity,
            message=message,
            targets=targets,
        )
        self.state.notifications.append(notification)
        self.log(f"notify_{kind.value}", ",".join(targets), message)
        return notification


@dataclass
class Snapshot:
    """分配前的狀態，用來和分配後比較。"""

    granted: dict[str, int]
    queue: list[str]

    @classmethod
    def take(cls, state: SimulationState) -> Snapshot:
        return cls(
            granted={d.id: d.granted_level for d in state.devices.values()},
            queue=list(state.deferred_queue),
        )


def _names(state: SimulationState, device_ids: list[str]) -> str:
    return ", ".join(state.devices[d_id].name for d_id in device_ids)


def report_allocation(
    state: SimulationState,
    recorder: EventRecorder,
    before: Snapshot,
    result: Allocation,
    cause: str,
    *,
    notify_climate: bool = True,
) -> None:
    """比較分配前後，記錄延後、從佇列啟動、拒絕、冷暖氣降檔等自動動作。

    notify_climate=False：這次分配只是因為溫度隨時間變化（沒有任何事件），
    冷暖氣降檔只寫進決策紀錄、不發通知，避免同一則通知每隔幾分鐘重複出現（規格 3.9）。
    """
    capacity = state.household.capacity_kw

    for d_id in result.refused:
        device = state.devices[d_id]
        need = device.desired_power_kw  # 呼叫時 desired 尚未被清為 0
        available = result.available_at_refusal.get(d_id, 0.0)
        recorder.notify(
            NotificationKind.REFUSED,
            f"{device.name} refused: needs {need:.2f} kW, only {available:.2f} kW available.",
            [d_id],
        )

    for d_id in state.deferred_queue:
        if d_id not in before.queue and d_id not in result.interrupted:
            device = state.devices[d_id]
            recorder.log(
                "defer",
                d_id,
                f"{device.name} postponed: not enough capacity",
                required_kw=device.desired_power_kw,
                total_kw=round(result.total_kw, 3),
                capacity_kw=capacity,
            )

    for d_id in result.started:
        if d_id in before.queue:
            recorder.log("start_from_queue", d_id, f"{state.devices[d_id].name} started from queue")

    # 冷暖氣被降檔：新的批准檔位比「之前的批准檔位」和「想要的檔位」都低
    lowered = [
        d
        for d in sorted(state.devices.values(), key=lambda d: d.id)
        if d.device_class is DeviceClass.COMFORT
        and d.granted_level < min(before.granted.get(d.id, 0), d.desired_level)
    ]
    if not lowered:
        return
    gainers = [
        d.id
        for d in sorted(state.devices.values(), key=lambda d: d.id)
        if d.granted_level > before.granted.get(d.id, 0)
    ]
    reason = f"power needed for {_names(state, gainers)}" if gainers else cause
    rooms = sorted({state.rooms[d.room_id].name for d in lowered})
    message = f"Climate control in {' and '.join(rooms)} lowered: {reason}."
    for d in lowered:
        recorder.log(
            "lower_climate",
            d.id,
            reason,
            from_level=before.granted.get(d.id, 0),
            to_level=d.granted_level,
            room_temp_c=round(state.rooms[d.room_id].current_temp_c, 2),
        )
    if notify_climate:
        recorder.notify(NotificationKind.CLIMATE_LOWERED, message, [d.id for d in lowered])


def update_warnings(state: SimulationState, recorder: EventRecorder, result: Allocation) -> None:
    """依目前用電更新三種警告，狀態有變化時寫進決策紀錄（提案 6.8）。"""
    capacity = state.household.capacity_kw
    total = state.total_granted_kw()
    active = state.active_warnings

    high = WarningKind.HIGH_LOAD.value in active
    if high and total < HIGH_LOAD_OFF * capacity:
        high = False
    elif not high and total >= HIGH_LOAD_ON * capacity - EPSILON:
        high = True

    queued = set(state.deferred_queue)
    managed = any(
        derive_status(d, queued=d.id in queued)
        in (DeviceStatus.THROTTLED, DeviceStatus.SUSPENDED, DeviceStatus.DEFERRED)
        for d in state.devices.values()
    )
    overload = result.overload or total > capacity + EPSILON

    for kind, on in (
        (WarningKind.HIGH_LOAD, high),
        (WarningKind.LOAD_MANAGEMENT_ACTIVE, managed),
        (WarningKind.OVERLOAD, overload),
    ):
        was_on = kind.value in active
        if on and not was_on:
            active[kind.value] = state.minute
            recorder.log(
                "warning_on", kind.value, "condition became active", total_kw=round(total, 3)
            )
        elif was_on and not on:
            del active[kind.value]
            recorder.log("warning_off", kind.value, "condition cleared", total_kw=round(total, 3))
