"""把 JSON 種子資料轉成 SimulationState（提案 5.1 scenario loader）。

情境預設（presets.py）會在種子狀態上再套用修改，所以這裡只負責「種子 → 狀態」。
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from app.engine.domain import (
    ClimateMode,
    Device,
    DeviceClass,
    DomainError,
    Household,
    Resident,
    Room,
    RoutineEntry,
)
from app.engine.state import SimulationState

SEED_PATH = Path(__file__).with_name("seed.json")


def parse_hhmm(text: str) -> int:
    """'18:30' → 1110（一天中的第幾分鐘）。"""
    try:
        hours, minutes = (int(part) for part in text.split(":"))
    except ValueError as exc:
        raise DomainError(f"時間格式必須是 HH:MM，收到 {text!r}") from exc
    if not (0 <= hours < 24 and 0 <= minutes < 60):
        raise DomainError(f"時間超出範圍：{text}")
    return hours * 60 + minutes


def read_seed(path: Path = SEED_PATH) -> dict[str, Any]:
    """讀取種子 JSON，回傳原始 dict。"""
    return json.loads(path.read_text(encoding="utf-8"))


def _build_device(raw: dict[str, Any]) -> Device:
    """把一筆裝置 JSON 轉成 Device，字串型別欄位轉成 Enum。"""
    data = dict(raw)
    data["device_class"] = DeviceClass(data["device_class"])
    if data.get("climate_mode") is not None:
        data["climate_mode"] = ClimateMode(data["climate_mode"])
    device = Device(**data)
    # 基本負載永遠想以最高檔運轉（提案 6.2：always on at a fixed level）
    if device.device_class is DeviceClass.ESSENTIAL:
        device.desired_level = device.max_level
    return device


def build_state(data: dict[str, Any]) -> SimulationState:
    """由種子 dict 建立並驗證 SimulationState。傳進來的 dict 不會被修改。"""
    data = copy.deepcopy(data)
    state = SimulationState(
        minute=parse_hhmm(data.get("start_time", "00:00")),
        household=Household(**data["household"]),
        rooms={r["id"]: Room(**r) for r in data.get("rooms", [])},
        devices={d["id"]: _build_device(d) for d in data.get("devices", [])},
        residents={r["id"]: Resident(**r) for r in data.get("residents", [])},
        routines=[
            RoutineEntry(
                resident_id=e["resident_id"],
                minute_of_day=parse_hhmm(e["time"]),
                location=e["location"],
            )
            for e in data.get("routines", [])
        ],
    )
    state.validate()
    return state


def load_seed(path: Path = SEED_PATH) -> SimulationState:
    """載入種子家庭。每次呼叫都回傳全新的狀態，可用於重設。"""
    return build_state(read_seed(path))
