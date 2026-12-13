"""執行中修改設定（提案 3、6.9 Configuration changes at runtime）。"""

from __future__ import annotations

import dataclasses

import pytest

from app.engine.domain import (
    ClimateMode,
    Device,
    DeviceClass,
    DeviceStatus,
    DomainError,
    NotFoundError,
    RoutineEntry,
)
from app.engine.engine import Engine
from app.engine.scheduler import TimerKind
from app.engine.status import derive_status
from app.scenarios.loader import load_seed


@pytest.fixture
def engine() -> Engine:
    return Engine(load_seed())


def test_room_target_out_of_range_rejected(engine: Engine) -> None:
    with pytest.raises(DomainError):
        engine.upsert_room("living", "Living room", 31.0)
    assert engine.state.rooms["living"].target_temp_c == 25.0


def test_room_target_change_updates_thermostat(engine: Engine) -> None:
    engine.request_level("ac_study", 1)  # 書房 28 °C、目標 25 °C → 開機
    assert engine.state.devices["ac_study"].desired_level > 0
    engine.upsert_room("study", "Study", 30.0)  # 目標比室溫高 → 冷氣不需要運轉
    assert engine.state.devices["ac_study"].desired_level == 0
    assert engine.state.rooms["study"].current_temp_c == 28.0  # 室溫不受影響


def test_new_room_starts_at_outdoor_temp(engine: Engine) -> None:
    room = engine.upsert_room("garage", "Garage", 26.0)
    assert room.current_temp_c == engine.state.outdoor_temp_c


def test_delete_room_with_devices_or_residents_rejected(engine: Engine) -> None:
    with pytest.raises(DomainError, match="裝置"):
        engine.delete_room("kitchen")
    engine.upsert_room("garage", "Garage", 26.0)
    engine.move_resident("sam", "garage")
    with pytest.raises(DomainError, match="住戶"):
        engine.delete_room("garage")
    engine.move_resident("sam", "study")
    engine.delete_room("garage")
    assert "garage" not in engine.state.rooms
    with pytest.raises(NotFoundError):
        engine.delete_room("garage")


def test_delete_room_used_by_routine_rejected(engine: Engine) -> None:
    engine.upsert_room("garage", "Garage", 26.0)
    engine.set_routine("sam", [RoutineEntry("sam", 600, "garage")])
    with pytest.raises(DomainError, match="作息"):
        engine.delete_room("garage")


def test_delete_queued_device_leaves_queue(engine: Engine) -> None:
    engine.set_capacity(2.0)
    engine.request_level("ev_charger", 1)
    assert engine.state.deferred_queue == ["ev_charger"]
    engine.delete_device("ev_charger")
    assert engine.state.deferred_queue == []
    assert "ev_charger" not in engine.state.devices


def test_delete_running_device_releases_power(engine: Engine) -> None:
    engine.request_level("washer", 1)
    assert engine.state.total_granted_kw() == pytest.approx(0.25 + 1.8)
    engine.delete_device("washer")
    assert engine.state.total_granted_kw() == pytest.approx(0.25)
    assert all(t.target != "washer" for t in engine.scheduler.pending())


def test_delete_device_removes_its_schedules(engine: Engine) -> None:
    engine.add_schedule("dishwasher", engine.state.minute + 30)
    engine.delete_device("dishwasher")
    assert engine.state.schedules == {}


def test_edited_power_levels_take_effect(engine: Engine) -> None:
    engine.request_level("washer", 1)
    edited = dataclasses.replace(engine.state.devices["washer"], level_power_kw=[2.2])
    engine.upsert_device(edited)
    washer = engine.state.devices["washer"]
    assert washer.granted_level == 1
    assert washer.granted_power_kw == 2.2
    assert washer.remaining_minutes == 60  # 執行期狀態被保留


def test_fewer_levels_clamps_comfort_device(engine: Engine) -> None:
    engine.state.rooms["living"].current_temp_c = 30.0
    engine.request_level("ac_living", 1)
    assert engine.state.devices["ac_living"].desired_level == 3
    edited = dataclasses.replace(
        engine.state.devices["ac_living"], level_power_kw=[0.8], level_rates_c_per_min=[0.1]
    )
    engine.upsert_device(edited)
    ac = engine.state.devices["ac_living"]
    assert ac.desired_level == 1 and ac.granted_level == 1


def test_new_device_and_second_ac_rejected(engine: Engine) -> None:
    heater = Device(
        id="heater_study",
        name="Study heater",
        room_id="study",
        device_type="heater",
        device_class=DeviceClass.COMFORT,
        level_power_kw=[1.0],
        climate_mode=ClimateMode.HEATING,
        level_rates_c_per_min=[0.2],
    )
    engine.upsert_device(heater)
    assert derive_status(engine.state.devices["heater_study"]) is DeviceStatus.OFF

    second_ac = dataclasses.replace(heater, id="ac2", climate_mode=ClimateMode.COOLING)
    with pytest.raises(DomainError):
        engine.upsert_device(second_ac)
    assert "ac2" not in engine.state.devices


def test_new_essential_device_is_powered(engine: Engine) -> None:
    modem = Device(
        id="modem",
        name="Modem",
        room_id="study",
        device_type="router",
        device_class=DeviceClass.ESSENTIAL,
        level_power_kw=[0.05],
        interruptible=False,
    )
    engine.upsert_device(modem)
    assert engine.state.devices["modem"].granted_level == 1


def test_device_in_missing_room_rejected(engine: Engine) -> None:
    ghost = dataclasses.replace(engine.state.devices["kettle"], room_id="attic")
    with pytest.raises(NotFoundError):
        engine.upsert_device(ghost)


def test_add_and_delete_resident(engine: Engine) -> None:
    engine.upsert_resident("kim", "Kim", "bedroom")
    assert engine.state.residents["kim"].location == "bedroom"
    engine.set_routine("kim", [RoutineEntry("kim", 600, "living")])
    engine.delete_resident("kim")
    assert "kim" not in engine.state.residents
    assert all(e.resident_id != "kim" for e in engine.state.routines)
    assert "bedroom" in engine.state.vacating_until  # 他離開的房間進入寬限


def test_rename_resident_keeps_location(engine: Engine) -> None:
    engine.upsert_resident("sam", "Samantha", "living")
    assert engine.state.residents["sam"].name == "Samantha"
    assert engine.state.residents["sam"].location == "study"


def test_set_routine_reschedules_moves(engine: Engine) -> None:
    now = engine.state.minute  # 08:00
    engine.set_routine("sam", [RoutineEntry("sam", now + 10, "living")])
    engine.step(10)
    assert engine.state.residents["sam"].location == "living"
    # alex 的作息仍然有效（08:30 出門）
    engine.step(20)
    assert engine.state.residents["alex"].location is None
    moves = [t for t in engine.scheduler.pending() if t.kind is TimerKind.ROUTINE_MOVE]
    assert len(moves) == 4 + 1  # alex 4 筆 + sam 1 筆


def test_set_routine_rejects_unknown_room(engine: Engine) -> None:
    with pytest.raises(NotFoundError):
        engine.set_routine("sam", [RoutineEntry("sam", 600, "attic")])


def test_update_household_rejects_invalid_capacity_without_changing_profile(engine: Engine) -> None:
    with pytest.raises(DomainError):
        engine.update_household(0.0, 10.0, 12.0)
    household = engine.state.household
    assert (household.capacity_kw, household.outdoor_min_c, household.outdoor_max_c) == (
        6.0,
        26.0,
        34.0,
    )


def test_update_household_rejects_invalid_profile_without_changing_capacity(
    engine: Engine,
) -> None:
    with pytest.raises(DomainError):
        engine.update_household(7.0, 36.0, 30.0)
    household = engine.state.household
    assert (household.capacity_kw, household.outdoor_min_c, household.outdoor_max_c) == (
        6.0,
        26.0,
        34.0,
    )


def test_outdoor_profile_validation(engine: Engine) -> None:
    with pytest.raises(DomainError):
        engine.set_outdoor_profile(36.0, 30.0)
    assert engine.state.household.outdoor_min_c == 26.0
    engine.set_outdoor_profile(30.0, 40.0)
    assert engine.state.household.outdoor_max_c == 40.0
