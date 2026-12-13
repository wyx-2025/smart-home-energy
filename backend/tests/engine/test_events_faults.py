"""故障、警告、通知、決策紀錄與控制器關閉模式測試（提案 6.8、6.9、6.10）。

種子：容量 6.0 kW、基本負載 0.25 kW；08:00 Alex 在廚房、Sam 在書房。
"""

import pytest

from app.engine.domain import DeviceStatus, DomainError, NotificationKind, Severity, WarningKind
from app.engine.engine import Engine
from app.engine.status import derive_status
from app.scenarios.loader import load_seed


@pytest.fixture
def engine() -> Engine:
    return Engine(load_seed())


def status(engine: Engine, device_id: str) -> DeviceStatus:
    queued = device_id in engine.state.deferred_queue
    return derive_status(engine.state.devices[device_id], queued=queued)


def kinds(engine: Engine) -> list[NotificationKind]:
    return [n.kind for n in engine.state.notifications]


def actions(engine: Engine) -> list[str]:
    return [entry.action for entry in engine.state.log]


# ---------------------------------------------------------------- 通知


def test_refused_request_notifies_with_cause(engine):
    engine.set_capacity(2.0)
    engine.request_level("kettle", 1)
    note = engine.state.notifications[-1]
    assert note.kind is NotificationKind.REFUSED
    assert note.targets == ["kettle"]
    assert "Electric kettle refused" in note.message
    assert "1.80 kW" in note.message


def test_climate_lowered_names_rooms_and_cause(engine):
    """提案範例：「Climate control in Bedroom and Study lowered: power needed for Washer.」"""
    engine.move_resident("alex", "bedroom")
    engine.request_level("ac_bedroom", 1)
    engine.request_level("ac_study", 1)  # 兩台都高檔 1.4 + 1.4 + 0.25 = 3.05
    engine.set_capacity(4.0)
    engine.request_level("washer", 1)  # 需要 1.8：佇列排在冷氣升檔之後，所以先排隊
    assert status(engine, "washer") is DeviceStatus.DEFERRED
    engine.run_now("washer")  # 立即執行：兩台冷氣都被壓到最低檔
    note = engine.state.notifications[-1]
    assert note.kind is NotificationKind.CLIMATE_LOWERED
    assert note.message == (
        "Climate control in Bedroom and Study lowered: power needed for Washing machine."
    )
    assert "lower_climate" in actions(engine)


def _study_squeezes_bedroom(engine: Engine) -> None:
    """書房冷氣中檔、臥室冷氣（空房）拿剩下的電；室外突然變熱後書房需要高檔。"""
    engine.state.rooms["study"].current_temp_c = 25.6
    engine.set_capacity(0.25 + 0.6 + 1.4)
    engine.request_level("ac_study", 1)
    engine.request_level("ac_bedroom", 1)
    engine.set_outdoor_manual(50.0)


def test_temperature_only_tick_logs_climate_lowering_without_notifying(engine):
    """問題 2 的回歸測試：沒有任何事件、只是溫度變化時不發通知，只寫決策紀錄。"""
    _study_squeezes_bedroom(engine)
    notes_before = len(engine.state.notifications)
    fired = engine.tick()
    assert fired == []  # 這個 tick 沒有任何計時器
    assert engine.state.devices["ac_bedroom"].granted_level == 1  # 被降檔
    assert len(engine.state.notifications) == notes_before
    lowered = [e for e in engine.state.log if e.action == "lower_climate"]
    assert lowered[-1].target == "ac_bedroom"
    assert lowered[-1].minute == engine.state.minute


def test_event_triggered_climate_lowering_still_notifies(engine):
    _study_squeezes_bedroom(engine)  # 書房中檔 1.0 kW、臥室中檔 1.0 kW
    engine.set_capacity(0.25 + 1.0 + 0.6)  # 事件：模擬面板降低容量 → 臥室降到低檔
    assert engine.state.devices["ac_bedroom"].granted_level == 1
    assert kinds(engine)[-1] is NotificationKind.CLIMATE_LOWERED


def test_deferred_request_is_logged(engine):
    engine.set_capacity(2.0)
    engine.request_level("washer", 1)
    defer = [e for e in engine.state.log if e.action == "defer"]
    assert len(defer) == 1 and defer[0].target == "washer"
    assert defer[0].values["required_kw"] == 1.8


def test_interruption_notifies(engine):
    engine.request_level("ev_charger", 1)
    engine.set_capacity(3.0)
    assert NotificationKind.INTERRUPTED in kinds(engine)


# ---------------------------------------------------------------- 警告


def test_high_load_warning_with_hysteresis(engine):
    engine.request_level("ev_charger", 1)  # 3.55
    engine.request_level("washer", 1)  # 5.35 ≥ 0.9 × 6.0 = 5.4？否
    assert WarningKind.HIGH_LOAD.value not in engine.state.active_warnings
    engine.request_level("ac_study", 1)  # 書房冷氣低檔起跳，總量 ≥ 5.4
    assert WarningKind.HIGH_LOAD.value in engine.state.active_warnings
    engine.request_level("ac_study", 0)  # 回到 5.35：介於 5.1 和 5.4 之間，警告維持
    assert WarningKind.HIGH_LOAD.value in engine.state.active_warnings
    engine.request_level("washer", 0)  # 3.55 < 0.85 × 6.0 = 5.1：解除
    assert WarningKind.HIGH_LOAD.value not in engine.state.active_warnings


def test_load_management_warning_follows_deferred_devices(engine):
    engine.set_capacity(2.0)
    engine.request_level("washer", 1)
    assert WarningKind.LOAD_MANAGEMENT_ACTIVE.value in engine.state.active_warnings
    engine.cancel_queued("washer")
    assert WarningKind.LOAD_MANAGEMENT_ACTIVE.value not in engine.state.active_warnings


def test_overload_warning_when_non_interruptible_load_exceeds_capacity(engine):
    engine.request_level("oven", 1)
    engine.request_level("dishwasher", 1)
    engine.set_capacity(2.0)
    assert WarningKind.OVERLOAD.value in engine.state.active_warnings
    assert "warning_on" in actions(engine)


# ---------------------------------------------------------------- 故障


def test_fault_on_running_device_releases_power_and_loses_run(engine):
    engine.request_level("washer", 1)
    engine.step(10)
    engine.inject_fault("washer")
    assert status(engine, "washer") is DeviceStatus.FAULTED
    assert engine.state.total_granted_kw() == pytest.approx(0.25)
    assert NotificationKind.FAULTED in kinds(engine)
    with pytest.raises(DomainError):
        engine.request_level("washer", 1)  # 故障中不接受請求
    engine.repair_fault("washer")
    assert status(engine, "washer") is DeviceStatus.OFF  # 修好後回到 Off，不會自動續跑
    assert engine.state.devices["washer"].remaining_minutes is None


def test_fault_removes_device_from_queue_and_frees_capacity_for_others(engine):
    engine.set_capacity(2.5)
    engine.request_level("washer", 1)  # 2.05，運轉
    engine.request_level("dishwasher", 1)  # 放不下，排隊
    assert status(engine, "dishwasher") is DeviceStatus.DEFERRED
    engine.inject_fault("washer")
    assert status(engine, "dishwasher") is DeviceStatus.RUNNING  # 釋放的電重新分配


def test_faulted_ac_in_occupied_room(engine):
    engine.request_level("ac_study", 1)
    engine.inject_fault("ac_study")
    assert status(engine, "ac_study") is DeviceStatus.FAULTED
    engine.step(10)
    assert engine.state.devices["ac_study"].granted_level == 0
    assert engine.state.rooms["study"].current_temp_c > 28.0  # 沒冷氣，室溫往室外漂


def test_scheduled_start_of_faulted_device_is_skipped(engine):
    engine.add_schedule("washer", engine.state.minute + 5)
    engine.inject_fault("washer")
    engine.step(5)
    assert NotificationKind.SCHEDULE_SKIPPED in kinds(engine)
    assert status(engine, "washer") is DeviceStatus.FAULTED
    # 通知全部用英文，原因不會混進中文的錯誤訊息
    message = engine.state.notifications[-1].message
    assert message == "Scheduled start of Washing machine skipped: the device is faulted."


def test_scheduled_start_while_breaker_tripped_is_skipped(engine):
    engine.set_controller_enabled(False)
    engine.add_schedule("washer", engine.state.minute + 5)
    engine.request_level("ev_charger", 1)
    engine.request_level("oven", 1)
    engine.request_level("kettle", 1)  # 跳脫
    engine.step(5)
    message = engine.state.notifications[-1].message
    assert message == "Scheduled start of Washing machine skipped: the main breaker is tripped."


# ---------------------------------------------------------------- 控制器關閉模式


def test_controller_disabled_grants_everything_and_trips_on_overload(engine):
    engine.set_controller_enabled(False)
    engine.request_level("ev_charger", 1)  # 3.55
    assert status(engine, "ev_charger") is DeviceStatus.RUNNING
    engine.request_level("oven", 1)  # 5.55，仍在容量內
    assert not engine.state.household.breaker_tripped
    engine.request_level("kettle", 1)  # 7.35 > 6.0 → 跳脫
    assert engine.state.household.breaker_tripped
    assert engine.state.total_granted_kw() == 0  # 全屋斷電（含基本負載）
    note = engine.state.notifications[-1]
    assert note.kind is NotificationKind.BREAKER_TRIPPED
    assert note.severity is Severity.CRITICAL


def test_reset_breaker_restores_essentials_only(engine):
    engine.set_controller_enabled(False)
    engine.request_level("ev_charger", 1)
    engine.request_level("oven", 1)
    engine.request_level("kettle", 1)
    engine.reset_breaker()
    assert not engine.state.household.breaker_tripped
    assert engine.state.total_granted_kw() == pytest.approx(0.25)
    for device_id in ("ev_charger", "oven", "kettle"):
        assert status(engine, device_id) is DeviceStatus.OFF


def test_reset_breaker_when_not_tripped_is_rejected(engine):
    with pytest.raises(DomainError):
        engine.reset_breaker()


def test_reenabling_controller_resumes_allocation(engine):
    engine.set_controller_enabled(False)
    engine.set_controller_enabled(True)
    engine.set_capacity(2.0)
    result = engine.request_level("kettle", 1)
    assert result.refused  # 控制器重新接手


@pytest.mark.parametrize("capacity", [0, -1])
def test_invalid_capacity_rejected(engine, capacity):
    with pytest.raises(DomainError):
        engine.set_capacity(capacity)
