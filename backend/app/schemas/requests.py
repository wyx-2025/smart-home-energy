"""API 請求的資料格式。pydantic 會先檢查型別與基本範圍，業務規則交給引擎判斷。"""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.engine.domain import ClimateMode, DeviceClass

HHMM = r"^([01]\d|2[0-3]):[0-5]\d$"  # 時間格式 HH:MM，例如 "18:30"


# ---- 設定（提案 3 Household configuration）----


class HouseholdIn(BaseModel):
    """修改家庭容量與室外曲線。"""

    capacity_kw: float
    outdoor_min_c: float
    outdoor_max_c: float


class RoomIn(BaseModel):
    """新增 / 修改房間。目標溫度範圍（16–30 °C）由引擎檢查並回傳錯誤訊息。"""

    name: str = Field(min_length=1)
    target_temp_c: float
    heat_leak_k: float = 0.02


class DeviceIn(BaseModel):
    """新增 / 修改裝置規格。"""

    name: str = Field(min_length=1)
    room_id: str
    device_type: str = Field(min_length=1)
    device_class: DeviceClass
    level_power_kw: list[float] = Field(min_length=1)  # 各檔位功率，由低到高
    priority: int = 3
    interruptible: bool = True
    run_minutes: int | None = None
    climate_mode: ClimateMode | None = None
    level_rates_c_per_min: list[float] = Field(default_factory=list)


class ResidentIn(BaseModel):
    """新增 / 修改住戶。location 只在新增時當作起始位置。"""

    name: str = Field(min_length=1)
    location: str | None = None


class RoutineEntryIn(BaseModel):
    """作息的一筆：每天 time 時移動到 location（None = 出門）。"""

    time: str = Field(pattern=HHMM)
    location: str | None


# ---- 住戶操作 ----


class LevelIn(BaseModel):
    """開關裝置或調整檔位（0 = 關）。"""

    level: int = Field(ge=0)


class HoldIn(BaseModel):
    """房間優先保留。start 省略 = 立即開始；時間是「接下來第一次到達」的 HH:MM。"""

    start: str | None = Field(default=None, pattern=HHMM)
    end: str = Field(pattern=HHMM)


class ScheduleIn(BaseModel):
    """排程啟動：在接下來第一次到達 at 時請求裝置啟動。"""

    device_id: str
    at: str = Field(pattern=HHMM)
    level: int = Field(default=1, ge=1)


# ---- 模擬面板 ----


class StepIn(BaseModel):
    """前進幾個模擬分鐘（一次最多一天）。"""

    minutes: int = Field(default=1, ge=1, le=1440)


class SpeedIn(BaseModel):
    """時鐘速度：每秒真實時間跑幾個模擬分鐘。"""

    speed: float = Field(gt=0, le=120)


class OutdoorIn(BaseModel):
    """釘選室外溫度。"""

    temp_c: float = Field(ge=-30, le=50)


class CapacityIn(BaseModel):
    """模擬面板調整容量（不寫入資料庫，屬於測試操作）。"""

    capacity_kw: float


class MoveIn(BaseModel):
    """把住戶移到某房間，None = 出門。"""

    location: str | None


class ControllerIn(BaseModel):
    """開關負載控制器（提案 6.10）。"""

    enabled: bool
