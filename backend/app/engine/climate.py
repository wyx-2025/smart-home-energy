"""氣候模型：室外溫度曲線與室溫變化（提案 6.5、6.6）。

全部都是純函式：輸入目前的值，回傳新的值，不修改任何物件。
"""

from __future__ import annotations

import math
from collections.abc import Iterable

from app.engine.domain import MINUTES_PER_DAY, Device, Household, OutdoorMode, Room

PEAK_MINUTE = 14 * 60  # 最高溫出現在 14:00（提案 6.6）


def outdoor_temp(household: Household, minute: int) -> float:
    """回傳某個模擬分鐘的室外溫度。

    MANUAL 模式：回傳模擬面板釘選的固定值。
    PROFILE 模式：T(t) = T̄ + A·cos(2π(t − 840) / 1440)，
    其中 T̄ = (最高 + 最低) / 2、A = (最高 − 最低) / 2、t = 一天中的第幾分鐘。
    """
    if household.outdoor_mode is OutdoorMode.MANUAL and household.outdoor_manual_c is not None:
        return household.outdoor_manual_c
    mean = (household.outdoor_max_c + household.outdoor_min_c) / 2
    amplitude = (household.outdoor_max_c - household.outdoor_min_c) / 2
    t = minute % MINUTES_PER_DAY
    return mean + amplitude * math.cos(2 * math.pi * (t - PEAK_MINUTE) / MINUTES_PER_DAY)


def next_room_temp(room: Room, outdoor_c: float, devices: Iterable[Device]) -> float:
    """計算房間下一分鐘的溫度。

    T(t+1) = T(t) + k·(T_out − T(t)) + Σ s_j · r_j(g_j)
    - 第二項：往室外溫度漂移（k 越大散熱越快）
    - 第三項：房間內每台舒適型裝置依「批准檔位」的升降溫速率，暖氣 s=+1、冷氣 s=−1
    """
    drift = room.heat_leak_k * (outdoor_c - room.current_temp_c)
    hvac = sum(
        d.climate_mode.sign * d.rate_at(d.granted_level)
        for d in devices
        if d.climate_mode is not None and not d.faulted
    )
    return room.current_temp_c + drift + hvac
