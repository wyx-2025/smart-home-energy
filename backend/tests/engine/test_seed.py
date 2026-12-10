"""種子資料載入測試：確認與提案 5.4 的表格一致。"""

import pytest

from app.engine.domain import DeviceClass, DomainError
from app.scenarios.loader import build_state, load_seed, parse_hhmm, read_seed


def test_seed_matches_proposal_table():
    state = load_seed()
    assert state.household.capacity_kw == 6.0
    assert set(state.rooms) == {"living", "kitchen", "bedroom", "study"}
    assert len(state.devices) == 10
    assert state.devices["ev_charger"].power_at(1) == 3.3
    assert state.devices["dishwasher"].interruptible is False
    assert state.devices["ac_living"].level_power_kw == [0.8, 1.4, 2.0]
    assert state.clock_text == "Day 1 08:00"


def test_essential_devices_want_full_level():
    state = load_seed()
    essentials = [d for d in state.devices.values() if d.device_class is DeviceClass.ESSENTIAL]
    assert {d.id for d in essentials} == {"fridge", "router_lights"}
    assert all(d.desired_level == d.max_level for d in essentials)
    # 還沒跑負載管理器，所以全部都還沒拿到電
    assert state.total_granted_kw() == 0


def test_each_load_returns_a_fresh_state():
    first = load_seed()
    first.devices["kettle"].desired_level = 1
    assert load_seed().devices["kettle"].desired_level == 0


@pytest.mark.parametrize("text, minute", [("00:00", 0), ("08:00", 480), ("23:59", 1439)])
def test_parse_hhmm(text, minute):
    assert parse_hhmm(text) == minute


@pytest.mark.parametrize("text", ["24:00", "8", "ab:cd"])
def test_parse_hhmm_rejects_bad_input(text):
    with pytest.raises(DomainError):
        parse_hhmm(text)


def test_invalid_seed_is_rejected():
    data = read_seed()
    data["household"]["capacity_kw"] = 0
    with pytest.raises(DomainError):
        build_state(data)
