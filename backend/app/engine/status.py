"""由 desired / granted 推導裝置狀態（提案 6.2 狀態表）。"""

from app.engine.domain import Device, DeviceClass, DeviceStatus

TIMED_CLASSES = (DeviceClass.DEFERRABLE, DeviceClass.ON_DEMAND)


def derive_status(device: Device, *, queued: bool = False) -> DeviceStatus:
    """回傳裝置目前的狀態。

    queued：這台裝置是否在延後佇列裡（佇列由引擎管理，不存在 Device 上）。
    """
    d, g = device.desired_level, device.granted_level

    if device.faulted:
        return DeviceStatus.FAULTED
    if d == 0:
        # 舒適型已啟用但恆溫器判斷不需要運轉 → Idle；其餘 → Off
        if device.device_class is DeviceClass.COMFORT and device.enabled:
            return DeviceStatus.IDLE
        return DeviceStatus.OFF
    if g == d:
        return DeviceStatus.RUNNING
    if device.device_class is DeviceClass.COMFORT:
        return DeviceStatus.THROTTLED if g > 0 else DeviceStatus.SUSPENDED
    if device.device_class is DeviceClass.DEFERRABLE and queued:
        return DeviceStatus.DEFERRED
    # 其餘情況（例如被拒絕的 on-demand 請求）視為 Off：拒絕是事件，不是狀態
    return DeviceStatus.OFF


def is_committed(device: Device) -> bool:
    """可延後 / 隨需型且正在運轉 = committed，分配時不會被削減（提案 6.2）。"""
    return (
        device.device_class in TIMED_CLASSES
        and not device.faulted
        and device.desired_level > 0
        and device.granted_level == device.desired_level
    )
