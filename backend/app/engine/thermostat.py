"""恆溫器：依室溫、目標溫度與室外溫度決定舒適型裝置想要的檔位（規格 3.5）。"""

from __future__ import annotations

from app.engine.domain import ClimateMode, Device, Room

TURN_ON_ERROR = 0.5  # 誤差 ≥ 0.5 °C 時開機
TURN_OFF_ERROR = -0.5  # 誤差 ≤ −0.5 °C 時關機；兩者之間維持原狀（遲滯）
RESPONSE_MINUTES = 10.0  # τ：希望大約幾分鐘內把誤差拉回目標
EPSILON = 1e-9  # 浮點數比較的容許誤差


def temperature_error(device: Device, room: Room) -> float:
    """誤差 e：冷氣 e = T − T*（太熱為正），暖氣 e = T* − T（太冷為正）。"""
    if device.climate_mode is ClimateMode.COOLING:
        return room.current_temp_c - room.target_temp_c
    return room.target_temp_c - room.current_temp_c


def required_rate(device: Device, room: Room, outdoor_c: float) -> float:
    """需要的升降溫速率 q（°C/分鐘）= 抵銷室外漏熱 + 在 τ 分鐘內消除誤差。

    冷氣：q = k·(T_out − T) + max(e, 0) / τ
    暖氣：q = k·(T − T_out) + max(e, 0) / τ
    """
    assert device.climate_mode is not None
    leak = -device.climate_mode.sign * room.heat_leak_k * (outdoor_c - room.current_temp_c)
    error = temperature_error(device, room)
    return leak + max(error, 0.0) / RESPONSE_MINUTES


def level_for_rate(device: Device, rate: float) -> int:
    """運轉中時選「速率 ≥ q」的最低檔位；最高檔也不夠時用最高檔。

    因為選檔考慮了室外漏熱，房間在炎熱天氣也能回到目標溫度，不會卡在目標上方。
    """
    for level in range(1, device.max_level + 1):
        if device.rate_at(level) >= rate - EPSILON:
            return level
    return device.max_level


def standby_level(device: Device, room: Room, outdoor_c: float) -> int:
    """恆溫器暫時關著（Idle）時，下次開機大概需要的檔位：剛好抵銷「在目標溫度時」的漏熱。

    室外比目標涼（冷氣）或暖（暖氣）時，房間自己會往目標走，不會很快再開機 → 0。
    負載管理器用它替 Idle 的冷暖氣保留電力（規格 3.3）。
    """
    assert device.climate_mode is not None
    leak = -device.climate_mode.sign * room.heat_leak_k * (outdoor_c - room.target_temp_c)
    if leak <= EPSILON:
        return 0
    return level_for_rate(device, leak)


def update_thermostat(device: Device, room: Room, outdoor_c: float) -> None:
    """更新一台舒適型裝置的恆溫器開關與 desired_level。

    住戶沒開啟（enabled=False）時一律不運轉。
    開關用遲滯（hysteresis）避免溫度在目標附近時頻繁開關；開著時檔位由 level_for_rate() 決定。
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
    if device.thermostat_on:
        device.desired_level = level_for_rate(device, required_rate(device, room, outdoor_c))
    else:
        device.desired_level = 0
