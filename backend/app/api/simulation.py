"""模擬面板端點：時鐘、室外溫度、移動住戶、故障、容量、控制器、情境與重置（提案 6.6–6.11）。

這些是測試用操作，不寫入資料庫（重置除外）。
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import ServiceDep, apply
from app.engine.engine import Engine
from app.scenarios.presets import list_scenarios
from app.schemas.requests import CapacityIn, ControllerIn, MoveIn, OutdoorIn, SpeedIn, StepIn
from app.schemas.state import ScenarioOut, StateOut, state_out

router = APIRouter(prefix="/api/sim", tags=["simulation panel"])


def _set_paused(paused: bool):
    def command(engine: Engine) -> None:
        engine.clock.paused = paused

    return command


@router.post("/pause", response_model=StateOut)
async def pause(service: ServiceDep) -> StateOut:
    """暫停時鐘。"""
    return await apply(service, _set_paused(True))


@router.post("/resume", response_model=StateOut)
async def resume(service: ServiceDep) -> StateOut:
    """恢復時鐘，背景依速度自動前進。"""
    return await apply(service, _set_paused(False))


@router.post("/step", response_model=StateOut)
async def step(body: StepIn, service: ServiceDep) -> StateOut:
    """手動前進 N 個模擬分鐘（暫停時也可以用）。"""
    return await apply(service, lambda e: e.step(body.minutes))


@router.put("/speed", response_model=StateOut)
async def set_speed(body: SpeedIn, service: ServiceDep) -> StateOut:
    """設定時鐘速度（每秒幾個模擬分鐘）。"""

    def command(engine: Engine) -> None:
        engine.clock.speed = body.speed

    return await apply(service, command)


@router.put("/outdoor", response_model=StateOut)
async def pin_outdoor(body: OutdoorIn, service: ServiceDep) -> StateOut:
    """釘選室外溫度（手動模式）。"""
    return await apply(service, lambda e: e.set_outdoor_manual(body.temp_c))


@router.delete("/outdoor", response_model=StateOut)
async def resume_outdoor_profile(service: ServiceDep) -> StateOut:
    """取消釘選，恢復每日曲線。"""
    return await apply(service, lambda e: e.resume_outdoor_profile())


@router.post("/residents/{resident_id}/move", response_model=StateOut)
async def move_resident(resident_id: str, body: MoveIn, service: ServiceDep) -> StateOut:
    """手動移動住戶（只覆蓋到下一筆作息）。"""
    return await apply(service, lambda e: e.move_resident(resident_id, body.location))


@router.post("/devices/{device_id}/fault", response_model=StateOut)
async def inject_fault(device_id: str, service: ServiceDep) -> StateOut:
    """讓裝置故障。"""
    return await apply(service, lambda e: e.inject_fault(device_id))


@router.post("/devices/{device_id}/repair", response_model=StateOut)
async def repair_fault(device_id: str, service: ServiceDep) -> StateOut:
    """修復裝置（修好後回到 Off）。"""
    return await apply(service, lambda e: e.repair_fault(device_id))


@router.put("/capacity", response_model=StateOut)
async def set_capacity(body: CapacityIn, service: ServiceDep) -> StateOut:
    """臨時調整容量（測試用，不保存）。"""
    return await apply(service, lambda e: e.set_capacity(body.capacity_kw))


@router.put("/controller", response_model=StateOut)
async def set_controller(body: ControllerIn, service: ServiceDep) -> StateOut:
    """開關負載控制器（關閉 = 比較模式，超載會跳電）。"""
    return await apply(service, lambda e: e.set_controller_enabled(body.enabled))


@router.post("/breaker/reset", response_model=StateOut)
async def reset_breaker(service: ServiceDep) -> StateOut:
    """重設總開關。"""
    return await apply(service, lambda e: e.reset_breaker())


@router.get("/scenarios", response_model=list[ScenarioOut])
async def get_scenarios() -> list[ScenarioOut]:
    """列出 8 個測試情境。"""
    return [ScenarioOut(**item) for item in list_scenarios()]


@router.post("/scenarios/{name}", response_model=StateOut)
async def load(name: str, service: ServiceDep) -> StateOut:
    """載入測試情境（時鐘暫停，可用 step 逐步驗證）。"""
    await service.load_scenario(name)
    return await service.read(state_out)


@router.post("/reset", response_model=StateOut)
async def reset(service: ServiceDep) -> StateOut:
    """重置：所有設定回到種子家庭。"""
    await service.reset()
    return await service.read(state_out)
