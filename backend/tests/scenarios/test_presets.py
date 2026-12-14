"""提案 6.11 的 8 個情境：每個測試 = 測試指南的「初始條件 → 測試動作 → 預期行為」。

這些測試也是之後寫規格文件「Testing Guide」的依據：TA 在模擬面板做一樣的動作，應該看到一樣的結果。
"""

import pytest

from app.engine.domain import (
    DeviceStatus,
    DomainError,
    NotificationKind,
    OccupancyState,
    WarningKind,
)
from app.engine.engine import Engine
from app.engine.occupancy import effectively_occupied, room_occupancy
from app.engine.status import derive_status
from app.scenarios.presets import list_scenarios, load_scenario

CAPACITY = 6.0


def status(engine: Engine, device_id: str) -> DeviceStatus:
    queued = device_id in engine.state.deferred_queue
    return derive_status(engine.state.devices[device_id], queued=queued)


def last_kind(engine: Engine) -> NotificationKind:
    return engine.state.notifications[-1].kind


# ---------------------------------------------------------------- 共通


def test_all_eight_presets_are_listed():
    names = [s["name"] for s in list_scenarios()]
    assert len(names) == 8
    assert names[0] == "1_evening_return"


@pytest.mark.parametrize("name", [s["name"] for s in list_scenarios()])
def test_every_preset_loads_paused_and_within_capacity(name):
    engine = load_scenario(name)
    assert engine.clock.paused
    assert engine.state.total_granted_kw() <= engine.state.household.capacity_kw + 1e-9


def test_unknown_preset_rejected():
    with pytest.raises(DomainError):
        load_scenario("no_such_scenario")


def test_loading_twice_gives_identical_state():
    assert load_scenario("3_heatwave_washer").state == load_scenario("3_heatwave_washer").state


# ---------------------------------------------------------------- 1 傍晚回家


def evening_actions(engine: Engine) -> None:
    """情境 1 和 8 共用的測試動作。"""
    engine.move_resident("alex", "living")
    engine.move_resident("sam", "bedroom")
    engine.request_level("ac_living", 1)
    engine.request_level("ac_bedroom", 1)
    engine.request_level("oven", 1)
    engine.request_level("washer", 1)
    engine.request_level("ev_charger", 1)


def test_1_evening_return_queues_instead_of_overloading():
    engine = load_scenario("1_evening_return")
    evening_actions(engine)
    assert status(engine, "oven") is DeviceStatus.RUNNING
    assert status(engine, "ac_living") is DeviceStatus.RUNNING
    assert status(engine, "ac_bedroom") is DeviceStatus.RUNNING
    assert engine.state.deferred_queue == ["washer", "ev_charger"]
    assert engine.state.total_granted_kw() == pytest.approx(5.65)
    assert WarningKind.HIGH_LOAD.value in engine.state.active_warnings
    assert WarningKind.LOAD_MANAGEMENT_ACTIVE.value in engine.state.active_warnings
    # 烤箱 30 分鐘後跑完，洗衣機自動從佇列啟動
    engine.step(30)
    assert status(engine, "washer") is DeviceStatus.RUNNING


# ---------------------------------------------------------------- 2 水壺


def test_2_kettle_near_capacity():
    engine = load_scenario("2_kettle_near_capacity")
    assert engine.state.total_granted_kw() == pytest.approx(5.05)
    result = engine.request_level("kettle", 1)
    assert result.accepted
    assert status(engine, "ac_study") is DeviceStatus.SUSPENDED  # 書房沒人，最先讓出
    assert status(engine, "ac_living") is DeviceStatus.RUNNING
    assert engine.state.total_granted_kw() <= CAPACITY
    note = engine.state.notifications[-1]
    assert note.kind is NotificationKind.CLIMATE_LOWERED
    assert "Electric kettle" in note.message
    # 3 分鐘後水壺跑完，書房冷氣恢復
    engine.step(3)
    assert status(engine, "kettle") is DeviceStatus.OFF
    assert engine.state.devices["ac_study"].granted_level > 0


# ---------------------------------------------------------------- 3 熱浪


def test_3_heatwave_move_to_front_then_run_now():
    engine = load_scenario("3_heatwave_washer")
    assert engine.state.deferred_queue == ["ev_charger", "washer"]
    engine.move_to_front("washer")
    assert engine.state.deferred_queue == ["washer", "ev_charger"]
    assert status(engine, "washer") is DeviceStatus.DEFERRED  # 移到最前仍放不下
    assert engine.run_now("washer") is True
    assert status(engine, "washer") is DeviceStatus.RUNNING
    # 有人房間的冷氣被壓低，但都還有電
    for ac in ("ac_living", "ac_bedroom", "ac_study"):
        assert engine.state.devices[ac].granted_level >= 1
    assert last_kind(engine) is NotificationKind.CLIMATE_LOWERED
    assert "Washing machine" in engine.state.notifications[-1].message


# ---------------------------------------------------------------- 4 寬限


def test_4_vacancy_grace():
    engine = load_scenario("4_vacancy_grace")
    engine.move_resident("sam", "living")
    assert room_occupancy(engine.state, "study") is OccupancyState.VACATING
    engine.step(4)
    assert "study" in effectively_occupied(engine.state)
    engine.tick()
    assert room_occupancy(engine.state, "study") is OccupancyState.VACANT
    # 佔用不會直接關冷氣：容量足夠時書房冷氣仍運轉
    assert engine.state.devices["ac_study"].granted_level > 0


# ---------------------------------------------------------------- 5 臥室保留


def test_5_bedroom_hold():
    engine = load_scenario("5_bedroom_hold")
    assert status(engine, "ac_bedroom") is DeviceStatus.SUSPENDED
    engine.set_hold("bedroom", end_minute=23 * 60)
    assert status(engine, "ac_bedroom") is not DeviceStatus.SUSPENDED
    assert engine.state.devices["ac_bedroom"].granted_level == 1
    engine.cancel_hold("bedroom")
    # 保留結束後臥室還在 5 分鐘寬限內，仍視為有人：冷氣維持低檔
    assert room_occupancy(engine.state, "bedroom") is OccupancyState.VACATING
    assert engine.state.devices["ac_bedroom"].granted_level == 1
    engine.step(4)
    assert engine.state.devices["ac_bedroom"].granted_level == 1
    engine.step(1)  # 21:05 寬限結束
    assert status(engine, "ac_bedroom") is DeviceStatus.SUSPENDED
    assert engine.state.devices["ac_living"].granted_level == 3
    assert engine.state.notifications[-1].message == (
        "Climate control in Bedroom lowered: power needed for Living room AC."
    )


# ---------------------------------------------------------------- 6 冷氣故障


def test_6_ac_fault_frees_capacity_for_queue():
    engine = load_scenario("6_ac_fault")
    assert status(engine, "washer") is DeviceStatus.DEFERRED
    engine.inject_fault("ac_study")
    assert status(engine, "ac_study") is DeviceStatus.FAULTED
    assert status(engine, "washer") is DeviceStatus.RUNNING
    assert NotificationKind.FAULTED in [n.kind for n in engine.state.notifications]
    temp_before = engine.state.rooms["study"].current_temp_c
    engine.step(10)
    assert engine.state.rooms["study"].current_temp_c > temp_before
    engine.repair_fault("ac_study")
    assert status(engine, "ac_study") is DeviceStatus.OFF


# ---------------------------------------------------------------- 7 容量下降


def test_7_capacity_drop_interrupts_ev():
    engine = load_scenario("7_capacity_drop")
    engine.step(20)
    engine.set_capacity(3.0)
    assert status(engine, "ev_charger") is DeviceStatus.DEFERRED
    assert engine.state.deferred_queue[0] == "ev_charger"
    assert engine.state.devices["ev_charger"].remaining_minutes == 100
    assert status(engine, "washer") is DeviceStatus.RUNNING
    assert NotificationKind.INTERRUPTED in [n.kind for n in engine.state.notifications]


# ---------------------------------------------------------------- 8 沒有控制器


def test_8_same_evening_without_controller_trips_breaker():
    engine = load_scenario("8_evening_no_controller")
    engine.move_resident("alex", "living")
    engine.move_resident("sam", "bedroom")
    for device_id in ("ac_living", "ac_bedroom", "oven"):
        assert engine.request_level(device_id, 1).accepted  # 控制器關閉：無條件批准
    result = engine.request_level("washer", 1)  # 0.25 + 2.0 + 1.4 + 2.0 + 1.8 = 7.45 > 6.0
    assert result.breaker_tripped and not result.queued and not result.accepted
    assert engine.state.household.breaker_tripped
    assert engine.state.total_granted_kw() == 0
    assert last_kind(engine) is NotificationKind.BREAKER_TRIPPED
    # 跳脫後全屋斷電：非基本負載回到 Off、佇列清空、不會出現「負載管理中」
    assert engine.state.deferred_queue == []
    assert all(
        status(engine, d) is DeviceStatus.OFF for d in ("ac_living", "ac_bedroom", "oven", "washer")
    )
    assert engine.state.active_warnings == {}
    # 跳脫期間的請求一律拒絕，提示先重設
    with pytest.raises(DomainError, match="總開關已跳脫"):
        engine.request_level("ev_charger", 1)
    engine.reset_breaker()
    assert engine.state.total_granted_kw() == pytest.approx(0.25)


# ---------------------------------------------------------------- 測試指南 T19–T21


def _seed() -> Engine:
    from app.scenarios.loader import load_seed

    return Engine(load_seed())


def test_t19_power_is_reserved_for_an_idle_ac():
    engine = _seed()
    engine.request_level("ac_study", 1)
    engine.step(30)  # 08:30
    assert status(engine, "ac_study") is DeviceStatus.IDLE
    assert engine.state.rooms["study"].current_temp_c == pytest.approx(25.16, abs=0.01)
    engine.set_capacity(2.5)
    # 2.5 − 0.25 = 2.25 kW 沒人用，但要替 Idle 的書房冷氣保留低檔 0.6 kW
    assert engine.request_level("kettle", 1).refused
    assert engine.state.notifications[-1].message == (
        "Electric kettle refused: needs 1.80 kW, only 1.65 kW available."
    )
    # 佇列裝置要保留待機檔位（中檔 1.0 kW）：2.5 − 0.25 − 1.0 = 1.25 < 1.8
    engine.request_level("washer", 1)
    assert status(engine, "washer") is DeviceStatus.DEFERRED
    assert engine.state.total_granted_kw() == pytest.approx(0.25)
    engine.step(4)  # 08:34 書房冷氣重新開機
    assert status(engine, "ac_study") is DeviceStatus.RUNNING
    assert engine.state.devices["ac_study"].granted_power_kw == pytest.approx(1.0)
    assert status(engine, "washer") is DeviceStatus.DEFERRED
    assert engine.state.total_granted_kw() == pytest.approx(1.25)


def test_t20_temperature_only_reduction_is_logged_not_notified():
    engine = _seed()
    engine.set_capacity(2.0)
    engine.request_level("ac_study", 1)
    engine.request_level("ac_bedroom", 1)
    assert status(engine, "ac_study") is DeviceStatus.RUNNING
    assert status(engine, "ac_bedroom") is DeviceStatus.SUSPENDED
    assert engine.state.total_granted_kw() == pytest.approx(1.65)
    engine.step(30)  # 08:30
    assert status(engine, "ac_study") is DeviceStatus.IDLE
    assert engine.state.devices["ac_bedroom"].granted_power_kw == pytest.approx(1.0)
    engine.step(3)  # 08:33
    notes_before = len(engine.state.notifications)
    log_before = len(engine.state.log)
    engine.step(1)  # 08:34 書房冷氣重新開機，臥室冷氣被降到低檔
    assert engine.state.devices["ac_study"].granted_power_kw == pytest.approx(1.0)
    assert status(engine, "ac_bedroom") is DeviceStatus.THROTTLED
    assert engine.state.devices["ac_bedroom"].granted_power_kw == pytest.approx(0.6)
    assert engine.state.total_granted_kw() == pytest.approx(1.85)
    assert set(engine.state.active_warnings) == {
        WarningKind.HIGH_LOAD.value,
        WarningKind.LOAD_MANAGEMENT_ACTIVE.value,
    }
    assert len(engine.state.notifications) == notes_before  # 只是溫度變化：不發通知
    lowered = [e for e in engine.state.log[log_before:] if e.action == "lower_climate"]
    assert [(e.target, e.cause) for e in lowered] == [("ac_bedroom", "power needed for Study AC")]
    assert (lowered[0].values["from_level"], lowered[0].values["to_level"]) == (2, 1)
    # 對照：由事件（降低容量）造成的降檔仍然發通知
    engine.set_capacity(1.5)
    assert status(engine, "ac_bedroom") is DeviceStatus.SUSPENDED
    assert engine.state.notifications[-1].message == (
        "Climate control in Bedroom lowered: capacity changed to 1.50 kW."
    )
    assert set(engine.state.active_warnings) == {WarningKind.LOAD_MANAGEMENT_ACTIVE.value}


def test_t21_replacing_an_active_hold_starts_the_grace_period():
    engine = _seed()
    engine.set_hold("bedroom", end_minute=12 * 60)
    assert "bedroom" in effectively_occupied(engine.state)
    engine.set_hold("bedroom", end_minute=22 * 60, start_minute=20 * 60)
    assert room_occupancy(engine.state, "bedroom") is OccupancyState.VACATING
    assert "bedroom" in effectively_occupied(engine.state)
    engine.step(4)  # 08:04
    assert room_occupancy(engine.state, "bedroom") is OccupancyState.VACATING
    engine.step(1)  # 08:05
    assert room_occupancy(engine.state, "bedroom") is OccupancyState.VACANT
    assert "bedroom" not in effectively_occupied(engine.state)
    assert engine.state.holds["bedroom"].start_minute == 20 * 60
