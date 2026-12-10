"""SQLite 資料表：只存「設定」，不存執行期狀態（提案 5.1）。

存的：家庭容量與室外曲線、房間、裝置規格、住戶與作息。
不存的：目前檔位、佇列、計時器、警告、紀錄 —— 這些重開時由引擎從設定重新算出。
欄位名稱刻意和 seed.json 一致，資料庫內容可以直接轉成種子格式交給 build_state。
"""

from __future__ import annotations

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class HouseholdRow(SQLModel, table=True):
    """家庭設定，整張表只有 id=1 這一列。"""

    __tablename__ = "household"

    id: int = Field(default=1, primary_key=True)
    start_time: str = "08:00"  # 模擬開始時間 HH:MM
    capacity_kw: float  # 家庭總容量 C
    outdoor_min_c: float = 26.0  # 室外曲線最低溫
    outdoor_max_c: float = 35.0  # 室外曲線最高溫


class RoomRow(SQLModel, table=True):
    """一個房間的設定。current_temp_c 是重開或重置時的起始室溫。"""

    __tablename__ = "room"

    id: str = Field(primary_key=True)
    name: str
    target_temp_c: float
    current_temp_c: float
    heat_leak_k: float = 0.02


class DeviceRow(SQLModel, table=True):
    """一台裝置的規格。清單欄位用 JSON 欄存，例如 [0.8, 1.4, 2.0]。"""

    __tablename__ = "device"

    id: str = Field(primary_key=True)
    name: str
    room_id: str = Field(foreign_key="room.id", index=True)
    device_type: str
    device_class: str  # DeviceClass 的值，例如 "comfort"
    level_power_kw: list[float] = Field(sa_column=Column(JSON, nullable=False))
    priority: int = 3
    interruptible: bool = True
    run_minutes: int | None = None
    climate_mode: str | None = None  # ClimateMode 的值，只有舒適型有
    level_rates_c_per_min: list[float] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )


class ResidentRow(SQLModel, table=True):
    """住戶。location 是重開或重置時的起始位置（None = 不在家）。"""

    __tablename__ = "resident"

    id: str = Field(primary_key=True)
    name: str
    location: str | None = Field(default=None, foreign_key="room.id")


class RoutineRow(SQLModel, table=True):
    """作息表的一筆：某住戶每天幾點移動到哪個房間（提案 6.7）。"""

    __tablename__ = "routine"

    id: int | None = Field(default=None, primary_key=True)  # 自動遞增
    resident_id: str = Field(foreign_key="resident.id", index=True)
    time: str  # HH:MM
    location: str | None = Field(default=None, foreign_key="room.id")
