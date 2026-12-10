"""佔用追蹤：由住戶位置、空房寬限與優先保留推導房間是否「有人」（提案 6.7）。"""

from __future__ import annotations

from app.engine.domain import OccupancyState
from app.engine.state import SimulationState

VACANCY_GRACE_MINUTES = 5  # 最後一人離開後，房間維持「有人」的寬限時間


def room_occupancy(state: SimulationState, room_id: str) -> OccupancyState:
    """回傳房間的佔用狀態：有人 → Occupied；寬限計時中 → Vacating；否則 Vacant。"""
    if state.residents_in_room(room_id):
        return OccupancyState.OCCUPIED
    until = state.vacating_until.get(room_id)
    if until is not None and state.minute < until:
        return OccupancyState.VACATING
    return OccupancyState.VACANT


def hold_active(state: SimulationState, room_id: str) -> bool:
    """房間目前是否有生效中的優先保留。"""
    hold = state.holds.get(room_id)
    return hold is not None and hold.is_active(state.minute)


def effectively_occupied(state: SimulationState) -> set[str]:
    """負載管理器使用的「有效佔用」房間：Occupied、Vacating，或優先保留生效中。"""
    return {
        room_id
        for room_id in state.rooms
        if room_occupancy(state, room_id) is not OccupancyState.VACANT
        or hold_active(state, room_id)
    }
