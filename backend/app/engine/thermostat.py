"""恆溫器：依室溫與目標溫度決定舒適型裝置想要的檔位（提案 6.5）。"""

from __future__ import annotations

from app.engine.domain import ClimateMode, Device, Room

TURN_ON_ERROR = 0.5  # 誤差 ≥ 0.5 °C 時開機
TURN_OFF_ERROR = -0.5  # 誤差 ≤ −0.5 °C 時關機；兩者之間維持原狀（遲滯）


def temperature_error(device: Device, room: Room) -> float:
    """誤差 e：冷氣 e = T − T*（太熱為正），暖氣 e = T* − T（太冷為正）。"""
    if device.climate_mode is ClimateMode.COOLING:
        return room.current_temp_c - room.target_temp_c
    return room.target_temp_c - room.current_temp_c


def level_for_error(error: float, max_level: int) -> int:
    """運轉中時依誤差選檔位：e < 1 低檔、1 ≤ e < 2 中檔、e ≥ 2 高檔。"""
    if error >= 2:
        level = 3
    elif error >= 1:
        level = 2
    else:
        level = 1
    return min(level, max_level)


def update_thermostat(device: Device, room: Room) -> None:
    """更新一台舒適型裝置的恆溫器開關與 desired_level。

    住戶沒開啟（enabled=False）時一律不運轉。
    用遲滯（hysteresis）避免溫度在目標附近時頻繁開關。
    """
    if not device.enabled or device.faulted:
        device.thermostat_on = False
        device.desired_level = 0
        return
    error = temperature_error(device, room)
    if error >= TURN_ON_ERROR:
        device.thermostat_on = True
    elif error <= TURN_OFF_ERROR:
        device.thermostat_on = False
    # 介於兩者之間：保持上一次的 thermostat_on
    device.desired_level = level_for_error(error, device.max_level) if device.thermostat_on else 0
