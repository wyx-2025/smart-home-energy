"""情境預設：從種子狀態出發，套用初始條件後回傳一個暫停中的引擎（提案 6.11）。

每個情境是 presets/ 資料夾裡的一個 JSON 檔，格式：
{
  "name": "kettle_near_capacity",          # 與檔名相同
  "title": "...", "description": "...",    # 給模擬面板顯示
  "start_time": "15:00",                   # 模擬開始時間
  "household": {"capacity_kw": 6.0, "outdoor_manual_c": 35},  # 覆寫家庭設定
  "rooms": {"living": {"current_temp_c": 31}},               # 覆寫房間初始值
  "residents": {"alex": "living", "sam": null},              # 住戶初始位置
  "setup": [{"action": "request", "device": "ac_living", "level": 1}, ...]
}
setup 是載入時依序執行的指令（就像 TA 在面板上先按好的按鈕），支援的 action 見 ACTIONS。
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.engine.domain import DomainError, NotFoundError, OutdoorMode
from app.engine.engine import Engine
from app.scenarios.loader import build_state, parse_hhmm, read_seed

PRESETS_DIR = Path(__file__).with_name("presets")


def list_scenarios() -> list[dict[str, str]]:
    """列出所有情境的 name、title、description（依檔名排序）。"""
    result = []
    for path in sorted(PRESETS_DIR.glob("*.json")):
        data = _read(path)
        result.append(
            {"name": data["name"], "title": data["title"], "description": data["description"]}
        )
    return result


def load_scenario(name: str) -> Engine:
    """載入情境：種子 → 覆寫初始值 → 建立引擎 → 執行 setup 指令。時鐘維持暫停。"""
    path = PRESETS_DIR / f"{name}.json"
    if not path.is_file():
        raise NotFoundError(f"找不到情境 {name}")
    preset = _read(path)
    seed = read_seed()

    seed["start_time"] = preset.get("start_time", seed.get("start_time", "00:00"))
    household = dict(preset.get("household", {}))
    manual = household.pop("outdoor_manual_c", None)
    seed["household"].update(household)
    if manual is not None:  # 釘選室外溫度
        seed["household"]["outdoor_mode"] = OutdoorMode.MANUAL
        seed["household"]["outdoor_manual_c"] = manual
    for room in seed["rooms"]:
        room.update(preset.get("rooms", {}).get(room["id"], {}))
    for resident in seed["residents"]:
        if resident["id"] in preset.get("residents", {}):
            resident["location"] = preset["residents"][resident["id"]]

    engine = Engine(build_state(seed))
    for step in preset.get("setup", []):
        run_action(engine, step)
    engine.clock.paused = True
    return engine


def run_action(engine: Engine, step: dict[str, Any]) -> None:
    """執行一個 setup 指令。時間欄位用 HH:MM，換算成第一天的模擬分鐘。"""
    action = step["action"]
    handler = ACTIONS.get(action)
    if handler is None:
        raise DomainError(f"不支援的情境指令 {action}")
    handler(engine, step)


def _read(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


ACTIONS: dict[str, Callable[[Engine, dict[str, Any]], Any]] = {
    "request": lambda e, s: e.request_level(s["device"], s["level"]),
    "move": lambda e, s: e.move_resident(s["resident"], s["to"]),
    "set_capacity": lambda e, s: e.set_capacity(s["kw"]),
    "pin_outdoor": lambda e, s: e.set_outdoor_manual(s["temp_c"]),
    "set_hold": lambda e, s: e.set_hold(
        s["room"],
        parse_hhmm(s["end"]),
        parse_hhmm(s["start"]) if s.get("start") else None,
    ),
    "inject_fault": lambda e, s: e.inject_fault(s["device"]),
    "set_controller": lambda e, s: e.set_controller_enabled(s["enabled"]),
    "schedule": lambda e, s: e.add_schedule(s["device"], parse_hhmm(s["at"]), s.get("level", 1)),
}
