"""負載管理器測試：對照提案 6.3 的 8 個分配步驟與排序規則。

所有測試都從種子家庭（6.0 kW）出發。基本負載 = 冰箱 0.15 + 路由器照明 0.10 = 0.25 kW。
種子在 08:00 時 Alex 在廚房、Sam 在書房。
"""

import pytest

from app.engine.domain import DeviceStatus, DomainError, Resident
from app.engine.engine import Engine
from app.engine.status import derive_status
from app.scenarios.loader import load_seed


@pytest.fixture
def engine() -> Engine:
    return Engine(load_seed())


def status(engine: Engine, device_id: str) -> DeviceStatus:
    queued = device_id in engine.state.deferred_queue
    return derive_status(engine.state.devices[device_id], queued=queued)


def put_everyone_in(engine: Engine, *rooms: str) -> None:
    """把兩位住戶放進指定房間（直接設定位置，不經過 move_resident）。"""
    for resident, room in zip(engine.state.residents.values(), rooms, strict=False):
        resident.location = room
    engine.reallocate()


# ---------------------------------------------------------------- 步驟 1：基本負載


def test_essentials_are_powered_from_the_start(engine):
    assert engine.state.devices["fridge"].granted_level == 1
    assert engine.state.devices["router_lights"].granted_level == 1
    assert engine.state.total_granted_kw() == pytest.approx(0.25)


def test_essential_cannot_be_requested(engine):
    with pytest.raises(DomainError):
        engine.request_level("fridge", 0)


# ---------------------------------------------------------------- 步驟 4：on-demand


def test_kettle_granted_when_capacity_allows(engine):
    result = engine.request_level("kettle", 1)
    assert result.accepted and not result.refused
    assert status(engine, "kettle") is DeviceStatus.RUNNING
    assert engine.state.devices["kettle"].remaining_minutes == 3


def test_kettle_near_capacity_throttles_acs_but_starts(engine):
    """情境：冷氣接近滿載時開水壺。冷氣先保底最低檔，水壺優先於「升檔」。"""
    put_everyone_in(engine, "living", "bedroom")
    for ac in ("ac_living", "ac_bedroom"):
        engine.request_level(ac, 3)  # 2.0 + 1.4 + 0.25 = 3.65 kW，全部放得下
    assert status(engine, "ac_living") is DeviceStatus.RUNNING
    engine.state.household.capacity_kw = 4.5

    result = engine.request_level("kettle", 1)

    assert result.accepted
    assert engine.state.total_granted_kw() <= 4.5
    # 0.25 + 1.8 + 最低檔 (0.8 + 0.6) = 3.45，剩 1.05 只夠升部分檔位
    assert status(engine, "ac_living") is DeviceStatus.THROTTLED
    assert status(engine, "ac_bedroom") is DeviceStatus.THROTTLED


def test_kettle_refused_when_it_cannot_fit(engine):
    engine.state.household.capacity_kw = 2.0  # 0.25 + 1.8 = 2.05 > 2.0
    result = engine.request_level("kettle", 1)
    assert result.refused and not result.accepted
    # 拒絕是事件，不是狀態：水壺回到 Off
    assert status(engine, "kettle") is DeviceStatus.OFF
    assert engine.state.pending_requests == []


def test_on_demand_run_completes_and_turns_off(engine):
    engine.request_level("kettle", 1)
    engine.step(2)
    assert status(engine, "kettle") is DeviceStatus.RUNNING
    assert engine.state.devices["kettle"].remaining_minutes == 1
    engine.tick()  # 第 3 分鐘：跑完
    assert status(engine, "kettle") is DeviceStatus.OFF
    assert engine.state.total_granted_kw() == pytest.approx(0.25)


# ---------------------------------------------------------------- 步驟 2：committed


def test_committed_device_is_not_curtailed_by_new_request(engine):
    engine.request_level("washer", 1)  # 1.8 kW，馬上啟動
    assert status(engine, "washer") is DeviceStatus.RUNNING
    engine.state.household.capacity_kw = 3.0  # 0.25 + 1.8 = 2.05，剩 0.95
    result = engine.request_level("oven", 1)  # 2.0 kW 放不下
    assert result.refused
    assert status(engine, "washer") is DeviceStatus.RUNNING


# ---------------------------------------------------------------- 步驟 7：佇列


def test_deferrable_joins_queue_when_it_cannot_fit(engine):
    engine.state.household.capacity_kw = 2.0
    result = engine.request_level("washer", 1)
    assert result.queued
    assert status(engine, "washer") is DeviceStatus.DEFERRED
    # 容量恢復後自動啟動
    engine.state.household.capacity_kw = 6.0
    engine.reallocate()
    assert status(engine, "washer") is DeviceStatus.RUNNING
    assert engine.state.deferred_queue == []


def test_queue_head_blocks_everything_behind_it(engine):
    engine.state.household.capacity_kw = 3.0
    engine.request_level("ev_charger", 1)  # 3.3 kW，永遠放不下
    engine.request_level("washer", 1)  # 1.8 kW 其實放得下，但排在 EV 後面
    assert engine.state.deferred_queue == ["ev_charger", "washer"]
    assert status(engine, "washer") is DeviceStatus.DEFERRED


# ---------------------------------------------------------------- 步驟 5：立即執行


def test_run_now_order_jumps_the_queue_and_lowers_occupied_acs(engine):
    put_everyone_in(engine, "living", "bedroom")
    engine.request_level("ac_living", 3)
    engine.request_level("ac_bedroom", 3)
    engine.state.household.capacity_kw = 4.0
    engine.request_level("ev_charger", 1)
    engine.request_level("washer", 1)
    assert status(engine, "washer") is DeviceStatus.DEFERRED

    assert engine.run_now("washer") is True

    # 0.25 + 1.8 + 最低檔 0.8 + 0.6 = 3.45 ≤ 4.0：洗衣機啟動，冷氣被壓到接近最低檔
    assert status(engine, "washer") is DeviceStatus.RUNNING
    assert engine.state.devices["ac_living"].granted_level == 1
    assert engine.state.run_now_orders == []
    assert engine.state.deferred_queue == ["ev_charger"]


# ---------------------------------------------------------------- 步驟 3、6、8：舒適型


def test_occupied_room_ac_beats_unoccupied_room_ac(engine):
    put_everyone_in(engine, "study", "study")  # 只有書房有人
    engine.request_level("ac_study", 3)  # 1.4
    engine.request_level("ac_living", 3)  # 2.0，客廳沒人
    engine.state.household.capacity_kw = 2.0
    engine.reallocate()
    # 0.25 + 書房 1.4 = 1.65，剩 0.35 不夠客廳最低檔 0.8
    assert status(engine, "ac_study") is DeviceStatus.RUNNING
    assert status(engine, "ac_living") is DeviceStatus.SUSPENDED


def test_deferred_device_beats_unoccupied_room_ac(engine):
    put_everyone_in(engine, None, None)  # 沒有人在家
    engine.request_level("ac_living", 3)
    engine.state.household.capacity_kw = 2.5
    engine.request_level("washer", 1)
    # 佇列（步驟 7）先於無人房間冷氣（步驟 8）：0.25 + 1.8 = 2.05，冷氣放不下
    assert status(engine, "washer") is DeviceStatus.RUNNING
    assert status(engine, "ac_living") is DeviceStatus.SUSPENDED


def test_room_with_more_residents_is_served_first(engine):
    # 臥室 2 人（Sam、Kim），書房 1 人（Alex）；其餘條件相同
    engine.state.residents["kim"] = Resident(id="kim", name="Kim", location="bedroom")
    engine.state.residents["sam"].location = "bedroom"
    engine.state.residents["alex"].location = "study"
    engine.request_level("ac_bedroom", 3)
    engine.request_level("ac_study", 3)
    engine.state.household.capacity_kw = 0.25 + 0.6 + 0.6 + 0.4  # 最低檔後只夠一台升一檔
    engine.reallocate()
    assert engine.state.devices["ac_bedroom"].granted_level == 2  # 人多，先升
    assert engine.state.devices["ac_study"].granted_level == 1


def test_total_never_exceeds_capacity_in_a_busy_evening(engine):
    put_everyone_in(engine, "living", "bedroom")
    for device_id, level in [
        ("ac_living", 3),
        ("ac_bedroom", 3),
        ("ac_study", 3),
        ("washer", 1),
        ("dishwasher", 1),
        ("ev_charger", 1),
        ("oven", 1),
        ("kettle", 1),
    ]:
        engine.request_level(device_id, level)
        assert engine.state.total_granted_kw() <= 6.0 + 1e-9
    engine.step(120)
    assert engine.state.total_granted_kw() <= 6.0 + 1e-9


# ---------------------------------------------------------------- 替 Idle 冷暖氣保留電力（3.3）


def test_deferred_devices_do_not_start_while_occupied_acs_idle_in_heatwave():
    """恆溫器在目標附近會短暫關機；佇列裝置不能趁那一分鐘啟動、之後一直占住電。"""
    from app.scenarios.presets import load_scenario

    engine = load_scenario("3_heatwave_washer")  # EV、洗衣機排隊；三台冷氣高檔
    temps = []
    for _ in range(240):
        engine.tick()
        temps.extend(r.current_temp_c for r in engine.state.rooms.values() if r.id != "kitchen")
    assert engine.state.deferred_queue == ["ev_charger", "washer"]
    assert max(temps[-120:]) <= 25.8  # 冷氣能維持目標（遲滯上限 25.5 加上一分鐘的升溫）


def test_on_demand_keeps_minimum_for_idle_ac_in_occupied_room():
    from app.engine.engine import Engine
    from app.scenarios.loader import load_seed

    engine = Engine(load_seed())  # 08:00、室外 30 °C、Sam 在書房
    engine.set_capacity(2.0)
    engine.state.rooms["study"].current_temp_c = 25.0
    engine.request_level("ac_study", 1)  # 在遲滯區間內 → Idle
    assert engine.state.devices["ac_study"].desired_level == 0
    # 書房冷氣 Idle 但隨時會再開機：保留最低檔 0.6 kW → 只剩 2.0 − 0.25 − 0.6 = 1.15 kW
    result = engine.request_level("kettle", 1)  # 1.8 kW
    assert result.refused
    assert "only 1.15 kW available" in engine.state.notifications[-1].message
