"""計時器排程器測試：觸發時間、同分鐘的順序、取消。"""

import pytest

from app.engine.scheduler import Scheduler, TimerKind, next_daily


def test_timer_fires_exactly_on_its_minute():
    s = Scheduler()
    s.add(1080, TimerKind.SCHEDULED_START, "washer")
    assert s.pop_due(1079) == []
    fired = s.pop_due(1080)
    assert [t.target for t in fired] == ["washer"]
    assert len(s) == 0


def test_same_minute_follows_kind_order_then_insertion():
    s = Scheduler()
    # 故意用相反的順序加入
    s.add(600, TimerKind.RUN_COMPLETE, "kettle")
    s.add(600, TimerKind.SCHEDULED_START, "oven")
    s.add(600, TimerKind.ROUTINE_MOVE, "alex")
    s.add(600, TimerKind.ROUTINE_MOVE, "sam")
    order = [(t.kind, t.target) for t in s.pop_due(600)]
    assert order == [
        (TimerKind.ROUTINE_MOVE, "alex"),
        (TimerKind.ROUTINE_MOVE, "sam"),
        (TimerKind.SCHEDULED_START, "oven"),
        (TimerKind.RUN_COMPLETE, "kettle"),
    ]


def test_earlier_minute_fires_first():
    s = Scheduler()
    s.add(700, TimerKind.ROUTINE_MOVE, "later")
    s.add(650, TimerKind.RUN_COMPLETE, "earlier")
    assert [t.target for t in s.pop_due(700)] == ["earlier", "later"]


def test_cancel_removes_matching_timers_only():
    s = Scheduler()
    s.add(500, TimerKind.HOLD_END, "bedroom")
    s.add(500, TimerKind.HOLD_END, "study")
    assert s.cancel(TimerKind.HOLD_END, "bedroom") == 1
    assert [t.target for t in s.pop_due(500)] == ["study"]


@pytest.mark.parametrize(
    "now, minute_of_day, expected",
    [
        (480, 1080, 1080),  # 今天 08:00 → 今天 18:00
        (1080, 1080, 1080 + 1440),  # 剛好是現在 → 明天
        (1200, 420, 1440 + 420),  # 20:00 → 明天 07:00
    ],
)
def test_next_daily(now, minute_of_day, expected):
    assert next_daily(now, minute_of_day) == expected
