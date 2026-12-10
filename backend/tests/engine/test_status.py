"""裝置狀態推導測試：對照提案 6.2 的狀態表。"""

import pytest

from app.engine.domain import ClimateMode, Device, DeviceClass, DeviceStatus
from app.engine.status import derive_status, is_committed


def comfort(d=0, g=0, enabled=True, faulted=False) -> Device:
    return Device(
        id="ac",
        name="AC",
        room_id="bed",
        device_type="air_conditioner",
        device_class=DeviceClass.COMFORT,
        level_power_kw=[0.6, 1.0, 1.4],
        climate_mode=ClimateMode.COOLING,
        level_rates_c_per_min=[0.1, 0.2, 0.3],
        enabled=enabled,
        desired_level=d,
        granted_level=g,
        faulted=faulted,
    )


def timed(cls: DeviceClass, d=0, g=0) -> Device:
    return Device(
        id="dev",
        name="Dev",
        room_id="kitchen",
        device_type="washer",
        device_class=cls,
        level_power_kw=[1.8],
        run_minutes=60,
        desired_level=d,
        granted_level=g,
    )


@pytest.mark.parametrize(
    "device, queued, expected",
    [
        (comfort(d=0, enabled=False), False, DeviceStatus.OFF),
        (comfort(d=0, enabled=True), False, DeviceStatus.IDLE),
        (comfort(d=2, g=2), False, DeviceStatus.RUNNING),
        (comfort(d=3, g=1), False, DeviceStatus.THROTTLED),
        (comfort(d=2, g=0), False, DeviceStatus.SUSPENDED),
        (comfort(d=2, g=0, faulted=True), False, DeviceStatus.FAULTED),
        (timed(DeviceClass.DEFERRABLE, d=1, g=0), True, DeviceStatus.DEFERRED),
        (timed(DeviceClass.DEFERRABLE, d=1, g=1), False, DeviceStatus.RUNNING),
        (timed(DeviceClass.ON_DEMAND, d=0, g=0), False, DeviceStatus.OFF),
    ],
)
def test_derive_status(device, queued, expected):
    assert derive_status(device, queued=queued) is expected


def test_running_timed_device_is_committed():
    assert is_committed(timed(DeviceClass.DEFERRABLE, d=1, g=1))
    assert is_committed(timed(DeviceClass.ON_DEMAND, d=1, g=1))


def test_not_committed_cases():
    assert not is_committed(timed(DeviceClass.DEFERRABLE, d=1, g=0))  # 還在排隊
    assert not is_committed(comfort(d=2, g=2))  # 舒適型永遠不算 committed
