"""領域模型測試：功率查詢、輸入驗證、優先保留時間判斷。"""

import pytest

from app.engine.domain import (
    ClimateMode,
    Device,
    DeviceClass,
    DomainError,
    Household,
    PriorityHold,
    Room,
)


def make_ac(**overrides) -> Device:
    """建立一台三檔冷氣（提案 5.4 的客廳冷氣）。"""
    fields = dict(
        id="ac_living",
        name="Living room AC",
        room_id="living",
        device_type="air_conditioner",
        device_class=DeviceClass.COMFORT,
        level_power_kw=[0.8, 1.4, 2.0],
        priority=4,
        climate_mode=ClimateMode.COOLING,
        level_rates_c_per_min=[0.1, 0.2, 0.3],
    )
    fields.update(overrides)
    return Device(**fields)


def test_power_at_each_level():
    ac = make_ac()
    assert ac.max_level == 3
    assert ac.power_at(0) == 0.0
    assert ac.power_at(1) == 0.8
    assert ac.power_at(3) == 2.0


def test_power_at_invalid_level_raises():
    with pytest.raises(DomainError):
        make_ac().power_at(4)


def test_granted_and_desired_power():
    ac = make_ac(desired_level=3, granted_level=1)
    assert ac.desired_power_kw == 2.0
    assert ac.granted_power_kw == 0.8


def test_rate_at_and_climate_sign():
    ac = make_ac()
    assert ac.rate_at(0) == 0.0
    assert ac.rate_at(2) == 0.2
    assert ClimateMode.COOLING.sign == -1
    assert ClimateMode.HEATING.sign == 1


def test_valid_device_passes_validation():
    make_ac().validate()


@pytest.mark.parametrize(
    "overrides",
    [
        {"level_power_kw": []},
        {"level_power_kw": [0.8, 0.0, 2.0]},
        {"priority": 6},
        {"climate_mode": None},
        {"level_rates_c_per_min": [0.1]},
    ],
)
def test_invalid_comfort_device_rejected(overrides):
    with pytest.raises(DomainError):
        make_ac(**overrides).validate()


def test_deferrable_needs_run_minutes():
    washer = Device(
        id="washer",
        name="Washing machine",
        room_id="kitchen",
        device_type="washer",
        device_class=DeviceClass.DEFERRABLE,
        level_power_kw=[1.8],
    )
    with pytest.raises(DomainError):
        washer.validate()
    washer.run_minutes = 60
    washer.validate()


@pytest.mark.parametrize("capacity", [0, -1.5])
def test_capacity_must_be_positive(capacity):
    with pytest.raises(DomainError):
        Household(capacity_kw=capacity).validate()


@pytest.mark.parametrize("target, ok", [(16, True), (30, True), (15.9, False), (30.5, False)])
def test_room_target_range(target, ok):
    room = Room(id="bed", name="Bedroom", target_temp_c=target, current_temp_c=28)
    if ok:
        room.validate()
    else:
        with pytest.raises(DomainError):
            room.validate()


def test_hold_end_must_be_after_start():
    with pytest.raises(DomainError):
        PriorityHold(room_id="bed", start_minute=1200, end_minute=1200).validate(now=0)
    # 沒給開始時間時以「現在」為準
    with pytest.raises(DomainError):
        PriorityHold(room_id="bed", end_minute=100).validate(now=100)
    PriorityHold(room_id="bed", end_minute=101).validate(now=100)


def test_hold_is_active_window():
    hold = PriorityHold(room_id="bed", start_minute=1200, end_minute=1260)
    assert not hold.is_active(1199)
    assert hold.is_active(1200)
    assert hold.is_active(1259)
    assert not hold.is_active(1260)
