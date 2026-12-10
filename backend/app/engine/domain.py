"""領域模型：家庭、房間、裝置、住戶等資料結構（提案 5.3）。

時間一律用「模擬分鐘」整數表示：從模擬開始算起的第幾分鐘。
一天的第幾分鐘 = minute % 1440，例如 18:30 = 1110。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

MINUTES_PER_DAY = 1440
MIN_TARGET_TEMP = 16.0  # 提案 6.5：目標溫度下限（°C）
MAX_TARGET_TEMP = 30.0  # 提案 6.5：目標溫度上限（°C）


class DomainError(ValueError):
    """輸入不合法時拋出（提案 6.9 Invalid input），API 層會轉成錯誤訊息。"""


class NotFoundError(DomainError):
    """指定的 id 不存在（API 層會轉成 404）。"""


# ---------------------------------------------------------------- 列舉型別


class DeviceClass(Enum):
    """裝置的優先類別，決定負載管理器怎麼對待它（提案 6.2）。"""

    ESSENTIAL = "essential"  # 永遠開著，不能被削減
    COMFORT = "comfort"  # 空調 / 暖氣，可降檔，由恆溫器控制
    DEFERRABLE = "deferrable"  # 固定運轉時長，可延後（會進佇列）
    ON_DEMAND = "on_demand"  # 固定運轉時長，只能馬上啟動或被拒絕


class ClimateMode(Enum):
    """舒適型裝置是加熱還是冷卻，對應室溫公式裡的 s = +1 / -1（提案 6.5）。"""

    HEATING = "heating"
    COOLING = "cooling"

    @property
    def sign(self) -> int:
        """暖氣讓溫度上升（+1），冷氣讓溫度下降（-1）。"""
        return 1 if self is ClimateMode.HEATING else -1


class DeviceStatus(Enum):
    """裝置顯示用的狀態，一律由 desired / granted 推導，不另外儲存（提案 6.2）。"""

    OFF = "off"
    IDLE = "idle"  # 舒適型已啟用，但房間在目標溫度範圍內
    RUNNING = "running"  # 拿到全部想要的檔位
    THROTTLED = "throttled"  # 舒適型被降檔：0 < g < d
    SUSPENDED = "suspended"  # 舒適型完全沒拿到電：d > 0、g = 0
    DEFERRED = "deferred"  # 可延後型在佇列裡等待
    FAULTED = "faulted"  # 故障中


class OccupancyState(Enum):
    """房間的佔用狀態（提案 6.7）。"""

    OCCUPIED = "occupied"  # 至少有一位住戶在房間
    VACATING = "vacating"  # 沒人，但 5 分鐘寬限計時中
    VACANT = "vacant"  # 沒人，寬限已過


class OutdoorMode(Enum):
    """室外溫度來源（提案 6.6）。"""

    PROFILE = "profile"  # 依每日餘弦曲線
    MANUAL = "manual"  # 由模擬面板釘選固定值


# ---------------------------------------------------------------- 資料結構


@dataclass
class Household:
    """整個家庭的全域設定與狀態，只有一筆。"""

    capacity_kw: float  # 家庭總容量 C（kW）
    outdoor_mode: OutdoorMode = OutdoorMode.PROFILE
    outdoor_min_c: float = 26.0  # 曲線最低溫（02:00）
    outdoor_max_c: float = 35.0  # 曲線最高溫（14:00）
    outdoor_manual_c: float | None = None  # MANUAL 模式下的釘選溫度
    controller_enabled: bool = True  # False = 控制器關閉比較模式（提案 6.10）
    breaker_tripped: bool = False  # 控制器關閉且超載時跳脫

    def validate(self) -> None:
        """檢查設定是否合法，不合法就拋出 DomainError。"""
        if self.capacity_kw <= 0:
            raise DomainError("家庭容量必須大於 0 kW")
        if self.outdoor_min_c > self.outdoor_max_c:
            raise DomainError("室外最低溫不可高於最高溫")


@dataclass
class Room:
    """一個房間。室溫會隨時間往室外溫度漂移（提案 6.5）。"""

    id: str
    name: str
    target_temp_c: float  # 目標溫度 T*，限 16–30 °C
    current_temp_c: float  # 目前室溫 T
    heat_leak_k: float = 0.02  # 熱散失係數 k（每分鐘）

    def validate(self) -> None:
        """檢查目標溫度範圍與 k 值。"""
        if not MIN_TARGET_TEMP <= self.target_temp_c <= MAX_TARGET_TEMP:
            raise DomainError(f"目標溫度必須介於 {MIN_TARGET_TEMP:g}–{MAX_TARGET_TEMP:g} °C")
        if not 0 < self.heat_leak_k < 1:
            raise DomainError("熱散失係數 k 必須介於 0 和 1 之間")


@dataclass
class Device:
    """一台裝置的設定與執行期狀態。

    檔位（level）從 0 開始：0 = 關機，1 = 第一檔……
    level_power_kw[i] 是第 i+1 檔的功率，所以 len(level_power_kw) 就是最高檔。
    """

    id: str
    name: str
    room_id: str
    device_type: str  # 顯示用的類型，例如 "air_conditioner"、"washer"
    device_class: DeviceClass
    level_power_kw: list[float]  # 各檔位功率（kW），由低到高
    priority: int = 3  # 1–5，數字越大越重要（排序與中斷順序用）
    interruptible: bool = True  # 運轉中能否被中斷（提案 6.9）
    run_minutes: int | None = None  # 運轉時長，只有 deferrable / on-demand 需要
    climate_mode: ClimateMode | None = None  # 只有舒適型需要
    level_rates_c_per_min: list[float] = field(default_factory=list)  # 舒適型各檔升降溫速率

    # ---- 執行期狀態（不存資料庫）----
    enabled: bool = False  # 舒適型：住戶是否開啟恆溫器控制
    thermostat_on: bool = False  # 舒適型：恆溫器上一次的開關狀態（遲滯用）
    desired_level: int = 0  # d：住戶 / 恆溫器 / 排程想要的檔位
    granted_level: int = 0  # g：只有負載管理器能設定
    remaining_minutes: int | None = None  # 運轉中剩餘分鐘數
    started_at: int | None = None  # 開始運轉的模擬分鐘（中斷時「最晚啟動者先」用）
    faulted: bool = False

    @property
    def max_level(self) -> int:
        """最高檔位。"""
        return len(self.level_power_kw)

    def power_at(self, level: int) -> float:
        """回傳指定檔位的耗電（kW），檔位 0 為 0。"""
        if not 0 <= level <= self.max_level:
            raise DomainError(f"{self.name} 沒有第 {level} 檔")
        return 0.0 if level == 0 else self.level_power_kw[level - 1]

    def rate_at(self, level: int) -> float:
        """回傳舒適型裝置在指定檔位的升降溫速率（°C/分鐘），非舒適型為 0。"""
        if level == 0 or not self.level_rates_c_per_min:
            return 0.0
        return self.level_rates_c_per_min[level - 1]

    @property
    def granted_power_kw(self) -> float:
        """目前實際耗電（kW）。"""
        return self.power_at(self.granted_level)

    @property
    def desired_power_kw(self) -> float:
        """如果拿到想要的檔位會耗多少電（kW）。"""
        return self.power_at(self.desired_level)

    def validate(self) -> None:
        """檢查裝置設定是否合理。"""
        if not self.level_power_kw:
            raise DomainError(f"{self.name} 至少要有一個檔位")
        if any(p <= 0 for p in self.level_power_kw):
            raise DomainError(f"{self.name} 的檔位功率必須大於 0")
        if not 1 <= self.priority <= 5:
            raise DomainError("優先度必須介於 1–5")
        timed = self.device_class in (DeviceClass.DEFERRABLE, DeviceClass.ON_DEMAND)
        if timed and (self.run_minutes is None or self.run_minutes <= 0):
            raise DomainError(f"{self.name} 需要設定大於 0 的運轉時長")
        if self.device_class is DeviceClass.COMFORT:
            if self.climate_mode is None:
                raise DomainError(f"{self.name} 需要指定是暖氣或冷氣")
            if len(self.level_rates_c_per_min) != self.max_level:
                raise DomainError(f"{self.name} 的升降溫速率數量要和檔位數相同")


@dataclass
class Resident:
    """一位住戶。location 是房間 id，None 代表不在家。"""

    id: str
    name: str
    location: str | None = None


@dataclass
class RoutineEntry:
    """作息表的一筆：每天 minute_of_day 時，住戶移動到 location（提案 6.7）。"""

    resident_id: str
    minute_of_day: int  # 0–1439，例如 18:00 = 1080
    location: str | None  # 房間 id，None = 出門

    def validate(self) -> None:
        """檢查時間範圍。"""
        if not 0 <= self.minute_of_day < MINUTES_PER_DAY:
            raise DomainError("作息時間必須介於 00:00–23:59")


@dataclass
class PriorityHold:
    """房間優先保留：期間內房間視為有人（提案 6.7）。"""

    room_id: str
    end_minute: int  # 結束的模擬分鐘（必填）
    start_minute: int | None = None  # 開始的模擬分鐘，None = 立即開始

    def validate(self, now: int) -> None:
        """結束時間必須晚於開始時間（沒給開始時間就以現在為準）。"""
        start = now if self.start_minute is None else self.start_minute
        if self.end_minute <= start:
            raise DomainError("優先保留的結束時間必須晚於開始時間")

    def is_active(self, now: int) -> bool:
        """在 now 這一分鐘是否生效。"""
        start = self.start_minute if self.start_minute is not None else -1
        return start <= now < self.end_minute


@dataclass
class Schedule:
    """排程啟動：在 start_minute 時以 level 檔請求啟動裝置（提案 3）。"""

    id: str
    device_id: str
    start_minute: int  # 模擬分鐘
    level: int = 1


@dataclass
class LogEntry:
    """決策紀錄的一筆：記下每個自動動作的時間、原因與數值（提案 5.3）。"""

    minute: int  # 發生的模擬分鐘
    action: str  # 例如 "throttle"、"defer"、"refuse"
    target: str  # 受影響的裝置或房間 id
    cause: str  # 觸發原因的文字說明
    values: dict[str, float | int | str] = field(default_factory=dict)  # 相關數值


# ---------------------------------------------------------------- 警告與通知（提案 6.8）


class WarningKind(Enum):
    """警告：會「開始」也會「解除」的狀況。"""

    HIGH_LOAD = "high_load"  # Σg ≥ 0.9C 開始，Σg < 0.85C 解除
    LOAD_MANAGEMENT_ACTIVE = "load_management_active"  # 有裝置被降檔 / 暫停 / 延後
    OVERLOAD = "overload"  # Σg > C（嚴重）


class NotificationKind(Enum):
    """通知：一次性的事件。"""

    REFUSED = "refused"  # 請求被拒絕
    INTERRUPTED = "interrupted"  # 運轉中被中斷
    FAULTED = "faulted"  # 裝置故障
    REPAIRED = "repaired"  # 裝置修復
    SCHEDULE_SKIPPED = "schedule_skipped"  # 排程啟動被略過
    CLIMATE_LOWERED = "climate_lowered"  # 冷暖氣被降檔
    BREAKER_TRIPPED = "breaker_tripped"  # 總開關跳脫（控制器關閉模式）


class Severity(Enum):
    """通知的嚴重程度，前端用來決定顏色。"""

    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class Notification:
    """一則通知，訊息要寫出受影響的裝置 / 房間與原因（提案 6.8）。"""

    id: int  # 遞增編號，前端用來判斷哪些是新的
    minute: int
    kind: NotificationKind
    severity: Severity
    message: str
    targets: list[str] = field(default_factory=list)  # 受影響的裝置或房間 id
