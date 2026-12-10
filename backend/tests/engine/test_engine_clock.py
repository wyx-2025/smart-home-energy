"""引擎時鐘測試：tick 前進、多步前進、作息計時器每天重複。"""

import pytest

from app.engine.engine import Engine
from app.engine.scheduler import TimerKind
from app.scenarios.loader import load_seed


@pytest.fixture
def engine() -> Engine:
    return Engine(load_seed())  # 種子從 08:00 開始


def test_clock_starts_paused(engine):
    assert engine.clock.paused is True


def test_tick_advances_one_minute(engine):
    engine.tick()
    assert engine.state.clock_text == "Day 1 08:01"


def test_step_advances_many_minutes(engine):
    engine.step(60)
    assert engine.state.clock_text == "Day 1 09:00"


def test_step_rejects_zero(engine):
    with pytest.raises(ValueError):
        engine.step(0)


def test_routine_moves_resident_at_its_minute(engine):
    # Alex 的作息：08:30 出門
    engine.step(29)  # 08:29
    assert engine.state.residents["alex"].location == "kitchen"
    fired = engine.tick()  # 08:30
    assert (TimerKind.ROUTINE_MOVE, "alex") in [(t.kind, t.target) for t in fired]
    assert engine.state.residents["alex"].location is None


def test_routine_repeats_next_day(engine):
    engine.step(1440)  # 隔天 08:00：Sam 的 08:00 作息在第一天已過，隔天要再觸發
    assert engine.state.clock_text == "Day 2 08:00"
    assert engine.state.residents["sam"].location == "study"
    # 每筆作息永遠只有一個待觸發的計時器
    pending = [t for t in engine.scheduler.pending() if t.kind is TimerKind.ROUTINE_MOVE]
    assert len(pending) == len(engine.state.routines)


def test_same_inputs_give_same_results():
    """決定性：兩個從同一狀態出發的引擎，跑一樣的 tick 結果完全相同。"""
    a, b = Engine(load_seed()), Engine(load_seed())
    a.step(2000)
    b.step(2000)
    assert a.state == b.state
