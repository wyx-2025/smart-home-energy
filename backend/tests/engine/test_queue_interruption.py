"""延後佇列指令與中斷規則測試（提案 6.4、6.9）。

種子：容量 6.0 kW，基本負載 0.25 kW。
EV 3.3 kW 優先度 1 可中斷；洗衣機 1.8 kW 優先度 2 可中斷；
洗碗機 1.5 kW 不可中斷；烤箱 2.0 kW 不可中斷；水壺 1.8 kW 優先度 1 可中斷。
"""

import pytest

from app.engine.domain import DeviceStatus, DomainError
from app.engine.engine import Engine
from app.engine.status import derive_status
from app.scenarios.loader import load_seed


@pytest.fixture
def engine() -> Engine:
    return Engine(load_seed())


def status(engine: Engine, device_id: str) -> DeviceStatus:
    queued = device_id in engine.state.deferred_queue
    return derive_status(engine.state.devices[device_id], queued=queued)


def queue_three(engine: Engine) -> None:
    """容量 1.5 時三台 deferrable 都放不下（剩 1.25 kW），依序排進佇列。"""
    engine.state.household.capacity_kw = 1.5
    for device_id in ("ev_charger", "washer", "dishwasher"):
        engine.request_level(device_id, 1)
    assert engine.state.deferred_queue == ["ev_charger", "washer", "dishwasher"]


# ---------------------------------------------------------------- 佇列指令


def test_move_to_front(engine):
    queue_three(engine)
    engine.move_to_front("dishwasher")
    assert engine.state.deferred_queue == ["dishwasher", "ev_charger", "washer"]


def test_move_to_front_lets_a_smaller_device_start(engine):
    engine.state.household.capacity_kw = 3.0
    engine.request_level("ev_charger", 1)  # 3.3，放不下
    engine.request_level("washer", 1)  # 被 EV 擋住
    assert status(engine, "washer") is DeviceStatus.DEFERRED
    engine.move_to_front("washer")
    assert status(engine, "washer") is DeviceStatus.RUNNING
    assert engine.state.deferred_queue == ["ev_charger"]


def test_run_now_that_does_not_fit_keeps_waiting_with_its_order(engine):
    queue_three(engine)
    assert engine.run_now("washer") is False  # 0.25 + 1.8 = 2.05 > 1.5
    assert engine.state.run_now_orders == ["washer"]
    engine.state.household.capacity_kw = 2.1
    engine.reallocate()
    # 指令保留：容量一夠就優先啟動，即使 EV 排在它前面
    assert status(engine, "washer") is DeviceStatus.RUNNING
    assert engine.state.run_now_orders == []


def test_cancel_queued_device(engine):
    queue_three(engine)
    engine.cancel_queued("washer")
    assert engine.state.deferred_queue == ["ev_charger", "dishwasher"]
    assert status(engine, "washer") is DeviceStatus.OFF


@pytest.mark.parametrize("command", ["move_to_front", "run_now", "cancel_queued"])
def test_queue_commands_reject_device_not_in_queue(engine, command):
    with pytest.raises(DomainError):
        getattr(engine, command)("washer")


# ---------------------------------------------------------------- 中斷規則


def test_capacity_drop_interrupts_lowest_priority_first(engine):
    engine.request_level("ev_charger", 1)
    engine.request_level("washer", 1)  # 0.25 + 3.3 + 1.8 = 5.35
    engine.step(30)
    engine.state.household.capacity_kw = 4.0
    result = engine.reallocate()

    assert result.interrupted == ["ev_charger"]  # 優先度 1 < 洗衣機的 2
    assert status(engine, "washer") is DeviceStatus.RUNNING
    # 被中斷的 deferrable 回到佇列最前面，保留剩餘時間
    assert status(engine, "ev_charger") is DeviceStatus.DEFERRED
    assert engine.state.deferred_queue[0] == "ev_charger"
    assert engine.state.devices["ev_charger"].remaining_minutes == 120 - 30
    # 請求時間改成被中斷的那一分鐘（提案 6.4）
    assert engine.state.queued_since["ev_charger"] == engine.state.minute


def test_interrupted_device_resumes_with_remaining_time(engine):
    engine.request_level("ev_charger", 1)
    engine.step(30)
    engine.state.household.capacity_kw = 3.0
    engine.reallocate()
    assert status(engine, "ev_charger") is DeviceStatus.DEFERRED

    engine.state.household.capacity_kw = 6.0
    engine.tick()  # 恢復運轉
    assert status(engine, "ev_charger") is DeviceStatus.RUNNING
    engine.step(89)
    assert status(engine, "ev_charger") is DeviceStatus.RUNNING
    engine.tick()  # 剩下的 90 分鐘跑完
    assert status(engine, "ev_charger") is DeviceStatus.OFF


def test_equal_priority_interrupts_most_recently_started(engine):
    engine.request_level("ev_charger", 1)  # 優先度 1，先啟動
    engine.tick()
    engine.request_level("kettle", 1)  # 優先度 1，後啟動
    engine.state.household.capacity_kw = 4.0  # 0.25 + 3.3 + 1.8 = 5.35 > 4.0
    result = engine.reallocate()
    assert result.interrupted == ["kettle"]
    # 被中斷的 on-demand 直接回到 Off
    assert status(engine, "kettle") is DeviceStatus.OFF
    assert status(engine, "ev_charger") is DeviceStatus.RUNNING


def test_non_interruptible_devices_are_never_interrupted(engine):
    engine.request_level("dishwasher", 1)
    engine.request_level("oven", 1)  # 0.25 + 1.5 + 2.0 = 3.75
    engine.request_level("ac_study", 1)
    engine.state.household.capacity_kw = 2.0
    result = engine.reallocate()

    assert result.interrupted == []
    assert result.overload is True
    assert status(engine, "dishwasher") is DeviceStatus.RUNNING
    assert status(engine, "oven") is DeviceStatus.RUNNING
    # 超載時其他裝置一律拿不到電
    assert engine.state.devices["ac_study"].granted_level == 0
