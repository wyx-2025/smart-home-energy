"""負載管理器：決定每台裝置實際拿到幾檔（提案 5.2、6.3）。

allocate() 是純函式：只讀取狀態、回傳分配結果，不修改任何東西。
每次都「從零開始」重新分配，所以結果只取決於當下的狀態，容易測試也容易解釋。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.engine.domain import Device, DeviceClass
from app.engine.state import SimulationState
from app.engine.status import is_committed
from app.engine.thermostat import standby_level

EPSILON = 1e-9  # 浮點數比較的容許誤差（例如 0.1 + 0.2 不會剛好等於 0.3）


@dataclass
class Allocation:
    """一次分配的結果。"""

    granted: dict[str, int]  # device id → 批准的檔位
    capacity_kw: float
    started: list[str] = field(default_factory=list)  # 這次從佇列 / 立即執行 / 請求啟動的裝置
    refused: list[str] = field(default_factory=list)  # 被拒絕的 on-demand 請求
    interrupted: list[str] = field(default_factory=list)  # 分配前被中斷的運轉中裝置（引擎填入）
    overload: bool = False  # 基本負載 + 不可中斷負載就已超過容量（提案 6.9）
    breaker_tripped: bool = False  # 控制器關閉模式下超載跳脫（提案 6.10）
    available_at_refusal: dict[str, float] = field(default_factory=dict)  # 被拒絕時剩多少電
    total_kw: float = 0.0  # 分配後的總用電 Σg


class _Budget:
    """分配過程中的「剩餘容量」記帳本。"""

    def __init__(self, state: SimulationState) -> None:
        self.state = state
        self.capacity = state.household.capacity_kw
        self.granted: dict[str, int] = {d_id: 0 for d_id in state.devices}
        self.used = 0.0

    @property
    def remaining(self) -> float:
        """C − Σg。"""
        return self.capacity - self.used

    def try_set(self, device: Device, level: int, reserve: float = 0.0) -> bool:
        """如果把裝置調到 level 放得下就調整並回傳 True，否則不變並回傳 False。

        reserve：這次要保留給別的裝置、不能拿來用的電力（kW）。
        """
        extra = device.power_at(level) - device.power_at(self.granted[device.id])
        if extra > self.remaining - reserve + EPSILON:
            return False
        self.granted[device.id] = level
        self.used += extra
        return True

    def force_set(self, device: Device, level: int) -> None:
        """不檢查容量直接設定（只用在基本負載：永遠不能被削減）。"""
        self.used += device.power_at(level) - device.power_at(self.granted[device.id])
        self.granted[device.id] = level


def sort_key(state: SimulationState, device: Device) -> tuple:
    """同一步驟內的排序規則（提案 6.3）。

    1. 房間內實際在場人數，多的先
    2. 室溫與目標溫度的差距，大的先
    3. 裝置優先度，高的先
    4. 裝置 id，字母小的先（最後的平手判斷，確保結果固定）
    """
    room = state.rooms[device.room_id]
    present = len(state.residents_in_room(room.id))
    distance = abs(room.current_temp_c - room.target_temp_c)
    return (-present, -distance, -device.priority, device.id)


def _active_comfort(
    state: SimulationState, occupied: set[str], *, in_occupied: bool
) -> list[Device]:
    """恆溫器要求運轉（d > 0）的舒適型裝置，依房間是否有人篩選並排序。"""
    devices = [
        d
        for d in state.devices.values()
        if d.device_class is DeviceClass.COMFORT
        and not d.faulted
        and d.desired_level > 0
        and (d.room_id in occupied) == in_occupied
    ]
    return sorted(devices, key=lambda d: sort_key(state, d))


def standby_reserves(state: SimulationState, occupied: set[str]) -> tuple[float, float]:
    """有人房間裡「已開啟、但恆溫器暫時 Idle」的冷暖氣，要替它們保留多少電（規格 3.3）。

    恆溫器在目標附近會開開關關；如果趁它關著的那一分鐘就啟動長時間的裝置，
    裝置一旦 committed 就不會被削減，冷暖氣再開機時可能好幾個小時拿不到電。
    回傳 (最低檔保留, 維持目標所需檔位的保留)：
    - 新的 on-demand 與「立即執行」最多只能把有人房間壓到最低檔 → 只保留最低檔
    - 佇列中的 deferrable 排在有人房間的冷暖氣之後 → 保留維持目標所需的檔位
    """
    minimum = full = 0.0
    for d in state.devices.values():
        if (
            d.device_class is DeviceClass.COMFORT
            and d.enabled
            and not d.faulted
            and d.desired_level == 0
            and d.room_id in occupied
        ):
            level = standby_level(d, state.rooms[d.room_id], state.outdoor_temp_c)
            if level > 0:
                minimum += d.power_at(1)
                full += d.power_at(level)
    return minimum, full


def _raise_one_level_per_pass(budget: _Budget, devices: list[Device]) -> None:
    """每一輪每台裝置最多升一檔，一直重複到沒有任何裝置能再升為止（提案 6.3 步驟 6、8）。"""
    changed = True
    while changed:
        changed = False
        for device in devices:
            current = budget.granted[device.id]
            if current < device.desired_level and budget.try_set(device, current + 1):
                changed = True


def choose_interruptions(state: SimulationState) -> list[str]:
    """容量低於「基本 + 運轉中」負載時，挑出要中斷的裝置（提案 6.9）。

    只挑可中斷的 committed 裝置：優先度低的先；同優先度時最晚啟動的先。
    挑到總負載放得下為止。不可中斷的裝置永遠不會被挑中。
    """
    capacity = state.household.capacity_kw
    essential = sum(
        d.desired_power_kw
        for d in state.devices.values()
        if d.device_class is DeviceClass.ESSENTIAL and not d.faulted
    )
    committed = [d for d in state.devices.values() if is_committed(d)]
    load = essential + sum(d.desired_power_kw for d in committed)
    candidates = sorted(
        (d for d in committed if d.interruptible),
        key=lambda d: (d.priority, -(d.started_at or 0), d.id),
    )
    victims: list[str] = []
    for d in candidates:
        if load <= capacity + EPSILON:
            break
        victims.append(d.id)
        load -= d.desired_power_kw
    return victims


def allocate(state: SimulationState, occupied: set[str]) -> Allocation:
    """依提案 6.3 的 8 個步驟計算每台裝置的批准檔位。

    occupied：「有效佔用」的房間 id（有人、寬限中或有優先保留），由引擎計算後傳入。
    """
    budget = _Budget(state)
    result = Allocation(granted=budget.granted, capacity_kw=budget.capacity)
    devices = sorted(state.devices.values(), key=lambda d: d.id)
    queued = set(state.deferred_queue)

    # 步驟 1：基本負載，給到想要的檔位，永遠不削減
    for d in devices:
        if d.device_class is DeviceClass.ESSENTIAL and not d.faulted:
            budget.force_set(d, d.desired_level)

    # 步驟 2：運轉中的 deferrable / on-demand（committed），給滿。
    # 引擎在分配前已用 choose_interruptions() 中斷了放不下的可中斷裝置，
    # 所以這裡還放不下的只會是不可中斷裝置 → 超載，其他裝置一律拿不到電。
    for d in devices:
        if is_committed(d):
            budget.force_set(d, d.desired_level)
    if budget.remaining < -EPSILON:
        result.overload = True
        result.total_kw = budget.used
        return result

    # 步驟 3：有人房間的舒適型裝置，先各給最低檔
    occupied_comfort = _active_comfort(state, occupied, in_occupied=True)
    for d in occupied_comfort:
        budget.try_set(d, 1)
    reserve_min, reserve_full = standby_reserves(state, occupied)

    # 步驟 4：新的 on-demand 請求，依請求順序：給滿或拒絕
    for d_id in state.pending_requests:
        d = state.devices[d_id]
        if d.faulted:
            continue
        if budget.try_set(d, d.desired_level, reserve_min):
            result.started.append(d_id)
        else:
            result.refused.append(d_id)
            result.available_at_refusal[d_id] = max(budget.remaining - reserve_min, 0.0)

    # 步驟 5：被下令「立即執行」的佇列裝置，依下令順序；放不下就繼續排隊
    for d_id in state.run_now_orders:
        d = state.devices[d_id]
        if d_id in queued and not d.faulted and budget.try_set(d, d.desired_level, reserve_min):
            result.started.append(d_id)

    # 步驟 6：有人房間的舒適型裝置，逐檔往想要的檔位升
    _raise_one_level_per_pass(budget, occupied_comfort)

    # 步驟 7：佇列中的 deferrable，依佇列順序啟動；排頭放不下，後面全部不啟動
    for d_id in state.deferred_queue:
        if d_id in result.started:  # 步驟 5 已經啟動
            continue
        d = state.devices[d_id]
        if d.faulted:
            continue
        if not budget.try_set(d, d.desired_level, reserve_full):
            break
        result.started.append(d_id)

    # 步驟 8：沒人房間的舒適型裝置，從 0 開始逐檔往上升
    _raise_one_level_per_pass(budget, _active_comfort(state, occupied, in_occupied=False))

    result.total_kw = budget.used
    return result


def allocate_uncontrolled(state: SimulationState) -> Allocation:
    """控制器關閉模式：每台裝置都直接拿到想要的檔位（提案 6.10）。

    總用電超過容量時總開關跳脫：全部裝置拿不到電。跳脫後到重設前也一律沒電。
    """
    capacity = state.household.capacity_kw
    granted = {d_id: 0 for d_id in state.devices}
    result = Allocation(granted=granted, capacity_kw=capacity)
    if state.household.breaker_tripped:
        return result
    wanted = {d.id: d.desired_level for d in state.devices.values() if not d.faulted}
    total = sum(state.devices[d_id].power_at(level) for d_id, level in wanted.items())
    if total > capacity + EPSILON:
        result.breaker_tripped = True
        return result  # granted 全部維持 0
    granted.update(wanted)
    # 尚未運轉的 on-demand / deferrable 都會直接啟動
    result.started = [
        d_id
        for d_id in [*state.pending_requests, *state.deferred_queue]
        if not state.devices[d_id].faulted
    ]
    result.total_kw = total
    return result
