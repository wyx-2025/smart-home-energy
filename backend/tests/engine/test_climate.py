"""氣候模型與恆溫器測試（提案 6.5、6.6）。"""

import pytest

from app.engine.climate import next_room_temp, outdoor_temp
from app.engine.domain import ClimateMode, Device, DeviceClass, DeviceStatus, Household, Room
from app.engine.engine import Engine
from app.engine.status import derive_status
from app.engine.thermostat import level_for_error, update_thermostat
from app.scenarios.loader import load_seed


def household() -> Household:
    return Household(capacity_kw=6.0, outdoor_min_c=26.0, outdoor_max_c=34.0)


def room(temp: float, target: float = 25.0) -> Room:
    return Room(id="bed", name="Bedroom", target_temp_c=target, current_temp_c=temp)


def hvac(mode: ClimateMode = ClimateMode.COOLING, granted: int = 0) -> Device:
    return Device(
        id="hvac",
        name="HVAC",
        room_id="bed",
        device_type="air_conditioner",
        device_class=DeviceClass.COMFORT,
        level_power_kw=[0.6, 1.0, 1.4],
        climate_mode=mode,
        level_rates_c_per_min=[0.1, 0.2, 0.3],
        enabled=True,
        granted_level=granted,
    )


# ---------------------------------------------------------------- 室外溫度


@pytest.mark.parametrize(
    "hhmm, expected",
    [(14 * 60, 34.0), (2 * 60, 26.0), (8 * 60, 30.0), (20 * 60, 30.0)],
)
def test_outdoor_profile_peaks_at_14_and_bottoms_at_02(hhmm, expected):
    assert outdoor_temp(household(), hhmm) == pytest.approx(expected)


def test_outdoor_profile_repeats_every_day():
    assert outdoor_temp(household(), 1440 + 600) == pytest.approx(outdoor_temp(household(), 600))


def test_manual_pin_and_resume():
    engine = Engine(load_seed())
    engine.set_outdoor_manual(38.0)
    engine.step(60)
    assert engine.state.outdoor_temp_c == 38.0
    engine.resume_outdoor_profile()
    assert engine.state.outdoor_temp_c == pytest.approx(outdoor_temp(household(), 9 * 60))


# ---------------------------------------------------------------- 室溫公式


def test_room_drifts_toward_outdoor_without_hvac():
    # 28 + 0.02 × (38 − 28) = 28.2
    assert next_room_temp(room(28.0), 38.0, []) == pytest.approx(28.2)


def test_ac_on_low_holds_room_at_proposal_equilibrium():
    """提案範例：室外 35 °C、冷氣低檔 0.1 °C/min → 平衡溫度 35 − 0.1 / 0.02 = 30 °C。"""
    r, ac = room(35.0), hvac(granted=1)
    for _ in range(2000):
        r.current_temp_c = next_room_temp(r, 35.0, [ac])
    assert r.current_temp_c == pytest.approx(30.0, abs=1e-6)


def test_heater_pushes_temperature_up():
    heater = hvac(ClimateMode.HEATING, granted=2)
    # 20 + 0.02 × (10 − 20) + 0.2 = 20.0
    assert next_room_temp(room(20.0), 10.0, [heater]) == pytest.approx(20.0)


# ---------------------------------------------------------------- 恆溫器


@pytest.mark.parametrize("error, level", [(0.5, 1), (0.99, 1), (1.0, 2), (1.99, 2), (2.0, 3)])
def test_level_for_error(error, level):
    assert level_for_error(error, 3) == level


def test_thermostat_hysteresis_for_cooling():
    ac, r = hvac(), room(25.4)
    update_thermostat(ac, r)
    assert ac.desired_level == 0  # e = 0.4 < 0.5：還不開
    r.current_temp_c = 25.5
    update_thermostat(ac, r)
    assert ac.desired_level == 1  # e = 0.5：開機，低檔
    r.current_temp_c = 25.0
    update_thermostat(ac, r)
    assert ac.desired_level == 1  # e = 0：在遲滯區間內，維持開機
    r.current_temp_c = 24.5
    update_thermostat(ac, r)
    assert ac.desired_level == 0  # e = −0.5：關機
    r.current_temp_c = 25.0
    update_thermostat(ac, r)
    assert ac.desired_level == 0  # e = 0：在遲滯區間內，維持關機


def test_thermostat_for_heating_uses_reversed_error():
    heater, r = hvac(ClimateMode.HEATING), room(22.0, target=25.0)
    update_thermostat(heater, r)
    assert heater.desired_level == 3  # e = 25 − 22 = 3


def test_disabled_device_never_runs():
    ac = hvac()
    ac.enabled = False
    update_thermostat(ac, room(30.0))
    assert ac.desired_level == 0


# ---------------------------------------------------------------- 接上引擎


def test_ac_cools_occupied_room_and_steps_down():
    engine = Engine(load_seed())  # 書房 28 °C，目標 25 °C，Sam 在書房
    engine.request_level("ac_study", 1)
    assert engine.state.devices["ac_study"].desired_level == 3  # e = 3 → 高檔
    engine.step(60)
    study, ac = engine.state.rooms["study"], engine.state.devices["ac_study"]
    # 室溫接近目標後恆溫器降到低檔；上午室外約 31 °C，低檔平衡點約 26 °C
    assert study.current_temp_c < 26.5
    assert ac.desired_level == 1
    assert derive_status(ac) is DeviceStatus.RUNNING


def test_room_without_ac_warms_toward_outdoor():
    engine = Engine(load_seed())
    engine.set_outdoor_manual(36.0)
    engine.step(30)
    assert engine.state.rooms["kitchen"].current_temp_c > 28.0
