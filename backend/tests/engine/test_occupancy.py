"""佔用、寬限、優先保留與排程啟動測試（提案 6.7、3）。

種子 08:00：Alex 在廚房、Sam 在書房；Alex 08:30 出門，Sam 12:00 去廚房。
"""

import pytest

from app.engine.domain import DeviceStatus, DomainError, OccupancyState
from app.engine.engine import Engine
from app.engine.occupancy import effectively_occupied, room_occupancy
from app.engine.status import derive_status
from app.scenarios.loader import load_seed


@pytest.fixture
def engine() -> Engine:
    return Engine(load_seed())


def occ(engine: Engine, room_id: str) -> OccupancyState:
    return room_occupancy(engine.state, room_id)


# ---------------------------------------------------------------- 寬限


def test_room_is_vacating_for_five_minutes_after_last_resident_leaves(engine):
    engine.move_resident("sam", "living")  # 08:00 離開書房
    assert occ(engine, "study") is OccupancyState.VACATING
    engine.step(4)  # 08:04
    assert occ(engine, "study") is OccupancyState.VACATING
    assert "study" in effectively_occupied(engine.state)
    engine.tick()  # 08:05 = 離開時間 + 5
    assert occ(engine, "study") is OccupancyState.VACANT
    assert "study" not in effectively_occupied(engine.state)


def test_returning_resident_cancels_grace(engine):
    engine.move_resident("sam", "living")
    engine.step(2)
    engine.move_resident("sam", "study")
    assert occ(engine, "study") is OccupancyState.OCCUPIED
    assert "study" not in engine.state.vacating_until
    engine.move_resident("sam", "living")  # 再離開：重新計時 5 分鐘
    engine.step(4)
    assert occ(engine, "study") is OccupancyState.VACATING


def test_room_with_another_resident_stays_occupied(engine):
    engine.move_resident("alex", "study")
    engine.move_resident("sam", "living")
    assert occ(engine, "study") is OccupancyState.OCCUPIED


def test_routine_move_also_starts_grace(engine):
    engine.step(30)  # 08:30 Alex 依作息出門
    assert engine.state.residents["alex"].location is None
    assert occ(engine, "kitchen") is OccupancyState.VACATING


def test_manual_move_is_overridden_by_next_routine_entry(engine):
    engine.move_resident("sam", "living")
    engine.step(4 * 60)  # 12:00 Sam 的下一筆作息：去廚房
    assert engine.state.residents["sam"].location == "kitchen"


@pytest.mark.parametrize("resident, room", [("nobody", "study"), ("sam", "garage")])
def test_move_rejects_unknown_resident_or_room(engine, resident, room):
    with pytest.raises(DomainError):
        engine.move_resident(resident, room)


def test_occupancy_never_turns_comfort_device_off(engine):
    engine.request_level("ac_study", 1)
    engine.move_resident("sam", "living")
    engine.step(10)  # 書房已 Vacant
    ac = engine.state.devices["ac_study"]
    assert ac.enabled and ac.desired_level > 0
    assert derive_status(ac) is DeviceStatus.RUNNING  # 容量足夠時仍會運轉（步驟 8）


def test_vacant_room_ac_loses_to_occupied_room_ac(engine):
    engine.request_level("ac_study", 1)  # 1.4
    engine.request_level("ac_bedroom", 1)  # 1.4
    engine.move_resident("sam", "bedroom")
    engine.state.household.capacity_kw = 0.25 + 1.4 + 0.6  # 只夠一台高檔 + 一台低檔
    engine.step(10)
    assert (
        engine.state.devices["ac_bedroom"].granted_level
        >= engine.state.devices["ac_study"].granted_level
    )


# ---------------------------------------------------------------- 優先保留


def test_hold_makes_empty_room_effectively_occupied(engine):
    engine.set_hold("bedroom", end_minute=engine.state.minute + 60)
    assert occ(engine, "bedroom") is OccupancyState.VACANT  # 實際沒人
    assert "bedroom" in effectively_occupied(engine.state)  # 但視為有人


def test_hold_with_future_start(engine):
    start = engine.state.minute + 30
    engine.set_hold("bedroom", end_minute=start + 60, start_minute=start)
    assert "bedroom" not in effectively_occupied(engine.state)
    engine.step(30)
    assert "bedroom" in effectively_occupied(engine.state)


def test_hold_end_starts_grace_on_empty_room(engine):
    end = engine.state.minute + 20
    engine.set_hold("bedroom", end_minute=end)
    engine.step(20)
    assert "bedroom" not in engine.state.holds
    assert occ(engine, "bedroom") is OccupancyState.VACATING
    engine.step(5)
    assert occ(engine, "bedroom") is OccupancyState.VACANT


def test_new_hold_replaces_old_and_cancel_ends_it(engine):
    now = engine.state.minute
    engine.set_hold("bedroom", end_minute=now + 10)
    engine.set_hold("bedroom", end_minute=now + 120)
    engine.step(10)  # 舊保留的結束計時器已取消
    assert "bedroom" in engine.state.holds
    engine.cancel_hold("bedroom")
    assert "bedroom" not in engine.state.holds
    assert occ(engine, "bedroom") is OccupancyState.VACATING


def test_replacing_active_hold_with_future_hold_starts_grace(engine):
    now = engine.state.minute
    engine.set_hold("bedroom", end_minute=now + 240)
    engine.set_hold("bedroom", end_minute=now + 780, start_minute=now + 720)
    # 舊保留現在結束、新保留還沒開始：空房進入寬限，仍視為有人
    assert occ(engine, "bedroom") is OccupancyState.VACATING
    assert "bedroom" in effectively_occupied(engine.state)
    engine.step(5)
    assert occ(engine, "bedroom") is OccupancyState.VACANT
    assert "bedroom" not in effectively_occupied(engine.state)
    engine.step(715)  # 新保留開始
    assert "bedroom" in effectively_occupied(engine.state)


def test_replacing_active_hold_with_active_hold_needs_no_grace(engine):
    now = engine.state.minute
    engine.set_hold("bedroom", end_minute=now + 60)
    engine.set_hold("bedroom", end_minute=now + 120)
    assert occ(engine, "bedroom") is OccupancyState.VACANT  # 沒有多餘的寬限計時
    assert "bedroom" in effectively_occupied(engine.state)


def test_hold_end_must_be_after_start(engine):
    with pytest.raises(DomainError):
        engine.set_hold("bedroom", end_minute=engine.state.minute)


# ---------------------------------------------------------------- 排程啟動


def test_scheduled_start_fires_at_its_minute(engine):
    engine.add_schedule("washer", engine.state.minute + 15)
    engine.step(14)
    assert engine.state.devices["washer"].desired_level == 0
    engine.tick()
    assert derive_status(engine.state.devices["washer"]) is DeviceStatus.RUNNING
    assert engine.state.schedules == {}


def test_scheduled_start_goes_through_capacity_check(engine):
    engine.state.household.capacity_kw = 2.0
    engine.add_schedule("oven", engine.state.minute + 5)  # on-demand 2.0 放不下
    engine.add_schedule("washer", engine.state.minute + 5)  # deferrable 1.8 放不下
    engine.step(5)
    assert engine.state.devices["oven"].desired_level == 0  # 被拒絕
    assert engine.state.deferred_queue == ["washer"]  # 進佇列


def test_remove_schedule(engine):
    schedule = engine.add_schedule("washer", engine.state.minute + 5)
    engine.remove_schedule(schedule.id)
    engine.step(5)
    assert engine.state.devices["washer"].desired_level == 0


def test_schedule_in_the_past_rejected(engine):
    with pytest.raises(DomainError):
        engine.add_schedule("washer", engine.state.minute)
