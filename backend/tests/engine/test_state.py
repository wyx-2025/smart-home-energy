"""SimulationState 的查詢與關聯檢查測試。"""

import pytest

from app.engine.domain import ClimateMode, Device, DeviceClass, DomainError, Household, Room
from app.engine.state import SimulationState, format_clock


def small_state() -> SimulationState:
    return SimulationState(
        minute=480,
        household=Household(capacity_kw=6.0),
        rooms={"bed": Room(id="bed", name="Bedroom", target_temp_c=25, current_temp_c=28)},
    )


def ac(device_id: str, room_id: str = "bed") -> Device:
    return Device(
        id=device_id,
        name=device_id,
        room_id=room_id,
        device_type="air_conditioner",
        device_class=DeviceClass.COMFORT,
        level_power_kw=[0.6, 1.0, 1.4],
        climate_mode=ClimateMode.COOLING,
        level_rates_c_per_min=[0.1, 0.2, 0.3],
    )


@pytest.mark.parametrize(
    "minute, text", [(0, "Day 1 00:00"), (480, "Day 1 08:00"), (1440 + 1110, "Day 2 18:30")]
)
def test_format_clock(minute, text):
    assert format_clock(minute) == text


def test_total_granted_kw():
    state = small_state()
    state.devices["ac1"] = ac("ac1")
    state.devices["ac1"].granted_level = 2
    assert state.total_granted_kw() == pytest.approx(1.0)


def test_device_in_unknown_room_rejected():
    state = small_state()
    state.devices["ac1"] = ac("ac1", room_id="nowhere")
    with pytest.raises(DomainError):
        state.validate()


def test_two_air_conditioners_in_one_room_rejected():
    state = small_state()
    state.devices["ac1"] = ac("ac1")
    state.devices["ac2"] = ac("ac2")
    with pytest.raises(DomainError):
        state.validate()
