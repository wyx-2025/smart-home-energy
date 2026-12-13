"""REST API 與 WebSocket（提案 5.1）。"""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def device(state: dict, device_id: str) -> dict:
    return next(d for d in state["devices"] if d["id"] == device_id)


def room(state: dict, room_id: str) -> dict:
    return next(r for r in state["rooms"] if r["id"] == room_id)


# ---------------------------------------------------------------- 監看


def test_state_shape(client: TestClient) -> None:
    state = client.get("/api/state").json()
    assert state["clock"] == {"minute": 480, "text": "Day 1 08:00", "paused": True, "speed": 1.0}
    assert state["household"]["capacity_kw"] == 6.0
    assert state["household"]["total_power_kw"] == 0.25
    assert len(state["devices"]) == 10
    assert len(state["rooms"]) == 4
    assert device(state, "fridge")["status"] == "running"
    assert room(state, "study")["occupancy"] == "occupied"
    sam = next(r for r in state["residents"] if r["id"] == "sam")
    assert sam["routine"][0] == {"time": "08:00", "location": "study"}


def test_notifications_and_log(client: TestClient) -> None:
    client.put("/api/sim/capacity", json={"capacity_kw": 1.0})
    client.post("/api/devices/kettle/level", json={"level": 1})
    notes = client.get("/api/notifications").json()
    assert notes[-1]["kind"] == "refused"
    assert client.get("/api/notifications", params={"after_id": notes[-1]["id"]}).json() == []
    log = client.get("/api/log", params={"limit": 5}).json()
    assert len(log) <= 5
    assert log[0]["minute"] >= log[-1]["minute"]  # 最新的在前面


# ---------------------------------------------------------------- 設定


def test_config_survives_restart(tmp_path: Path) -> None:
    url = f"sqlite:///{tmp_path / 'restart.db'}"
    with TestClient(create_app(url)) as first:
        assert (
            first.put(
                "/api/rooms/bedroom", json={"name": "Bedroom", "target_temp_c": 23}
            ).status_code
            == 200
        )
        first.put("/api/rooms/garage", json={"name": "Garage", "target_temp_c": 27})
        first.delete("/api/devices/kettle")
        first.put("/api/residents/kim", json={"name": "Kim", "location": "garage"})
        first.put("/api/residents/kim/routine", json=[{"time": "09:00", "location": "living"}])
        first.put(
            "/api/household",
            json={"capacity_kw": 7.0, "outdoor_min_c": 25, "outdoor_max_c": 36},
        )
        first.put("/api/sim/capacity", json={"capacity_kw": 3.0})  # 測試操作，不保存

    with TestClient(create_app(url)) as second:
        state = second.get("/api/state").json()
    assert room(state, "bedroom")["target_temp_c"] == 23
    assert room(state, "garage")["name"] == "Garage"
    assert all(d["id"] != "kettle" for d in state["devices"])
    kim = next(r for r in state["residents"] if r["id"] == "kim")
    assert kim["location"] == "garage"
    assert kim["routine"] == [{"time": "09:00", "location": "living"}]
    assert state["household"]["capacity_kw"] == 7.0
    assert state["household"]["outdoor_max_c"] == 36


def test_put_device_create_and_edit(client: TestClient) -> None:
    body = {
        "name": "Study heater",
        "room_id": "study",
        "device_type": "heater",
        "device_class": "comfort",
        "level_power_kw": [0.5, 1.0],
        "climate_mode": "heating",
        "level_rates_c_per_min": [0.1, 0.2],
    }
    state = client.put("/api/devices/heater_study", json=body).json()
    assert device(state, "heater_study")["status"] == "off"
    body["priority"] = 5
    state = client.put("/api/devices/heater_study", json=body).json()
    assert device(state, "heater_study")["priority"] == 5


def test_rejected_household_update_changes_nothing(client: TestClient) -> None:
    # 容量不合法時，同一個請求裡的室外曲線也不能被套用（規格 3.11）
    response = client.put(
        "/api/household", json={"capacity_kw": 0, "outdoor_min_c": 10, "outdoor_max_c": 12}
    )
    assert response.status_code == 400
    household = client.get("/api/state").json()["household"]
    assert household["capacity_kw"] == 6.0
    assert (household["outdoor_min_c"], household["outdoor_max_c"]) == (26.0, 34.0)


def test_invalid_inputs_are_rejected(client: TestClient) -> None:
    # 提案 6.9 Invalid input：回傳 400 與錯誤訊息
    r = client.put("/api/rooms/living", json={"name": "Living room", "target_temp_c": 35})
    assert r.status_code == 400 and "目標溫度" in r.json()["detail"]
    r = client.put("/api/sim/capacity", json={"capacity_kw": 0})
    assert r.status_code == 400
    r = client.post("/api/queue/washer/run-now")
    assert r.status_code == 400 and "佇列" in r.json()["detail"]
    r = client.put("/api/rooms/living/hold", json={"start": "20:00", "end": "20:00"})
    assert r.status_code == 400 and "結束時間" in r.json()["detail"]
    r = client.put("/api/rooms/living/hold", json={"end": "08:00"})  # 現在就是 08:00
    assert r.status_code == 400
    r = client.put("/api/rooms/living/hold", json={"start": "22:00", "end": "06:00"})
    assert r.status_code == 200  # 跨午夜：22:00 到隔天 06:00
    r = client.delete("/api/rooms/kitchen")
    assert r.status_code == 400
    # 找不到 → 404；格式錯誤 → 422（pydantic）
    assert client.post("/api/devices/nope/level", json={"level": 1}).status_code == 404
    assert client.post("/api/sim/scenarios/nope").status_code == 404
    assert client.put("/api/rooms/living/hold", json={"end": "25:00"}).status_code == 422
    assert client.post("/api/devices/washer/level", json={"level": -1}).status_code == 422


# ---------------------------------------------------------------- 住戶操作


def test_request_queue_and_run_now(client: TestClient) -> None:
    client.put("/api/sim/capacity", json={"capacity_kw": 2.5})
    result = client.post("/api/devices/washer/level", json={"level": 1}).json()
    assert result == {
        "device_id": "washer",
        "accepted": True,
        "granted_level": 1,
        "queued": False,
        "refused": False,
        "breaker_tripped": False,
    }
    result = client.post("/api/devices/dishwasher/level", json={"level": 1}).json()
    assert result["queued"] is True
    client.post("/api/devices/ev_charger/level", json={"level": 1})

    state = client.post("/api/queue/ev_charger/front").json()
    assert state["deferred_queue"] == ["ev_charger", "dishwasher"]
    assert device(state, "ev_charger")["queue_position"] == 1

    assert client.post("/api/queue/dishwasher/run-now").json()["started"] is False
    state = client.delete("/api/queue/ev_charger").json()
    assert state["deferred_queue"] == ["dishwasher"]


def test_queue_shows_request_time_and_wait(client: TestClient) -> None:
    """提案 6.4：佇列項目顯示請求時間與已等待時間；移到最前不會改變請求時間。"""
    client.put("/api/sim/capacity", json={"capacity_kw": 2.5})
    client.post("/api/devices/washer/level", json={"level": 1})  # 08:00 直接運轉
    client.post("/api/devices/dishwasher/level", json={"level": 1})  # 08:00 排隊
    state = client.get("/api/state").json()
    assert device(state, "washer")["queued_at_minute"] is None  # 沒在排隊
    assert device(state, "dishwasher")["queued_at_text"] == "Day 1 08:00"
    assert device(state, "dishwasher")["waited_minutes"] == 0

    client.post("/api/sim/step", json={"minutes": 5})
    client.post("/api/devices/ev_charger/level", json={"level": 1})  # 08:05 排隊
    state = client.post("/api/queue/ev_charger/front").json()
    assert device(state, "dishwasher")["waited_minutes"] == 5
    assert device(state, "ev_charger")["queued_at_minute"] == 485
    assert device(state, "ev_charger")["waited_minutes"] == 0


def test_hold_and_schedule(client: TestClient) -> None:
    state = client.put("/api/rooms/bedroom/hold", json={"end": "09:00"}).json()
    hold = room(state, "bedroom")["hold"]
    assert hold["active"] and hold["end_minute"] == 540
    assert room(state, "bedroom")["effectively_occupied"]
    state = client.delete("/api/rooms/bedroom/hold").json()
    assert room(state, "bedroom")["hold"] is None

    state = client.post("/api/schedules", json={"device_id": "dishwasher", "at": "08:10"}).json()
    assert state["schedules"][0]["start_minute"] == 490
    state = client.post("/api/sim/step", json={"minutes": 10}).json()
    assert device(state, "dishwasher")["status"] == "running"
    assert state["schedules"] == []


# ---------------------------------------------------------------- 模擬面板


def test_simulation_panel(client: TestClient) -> None:
    state = client.put("/api/sim/outdoor", json={"temp_c": 38}).json()
    assert state["household"]["outdoor_mode"] == "manual"
    assert state["household"]["outdoor_temp_c"] == 38
    state = client.delete("/api/sim/outdoor").json()
    assert state["household"]["outdoor_mode"] == "profile"

    state = client.post("/api/sim/residents/sam/move", json={"location": None}).json()
    assert room(state, "study")["occupancy"] == "vacating"

    client.post("/api/devices/washer/level", json={"level": 1})
    state = client.post("/api/sim/devices/washer/fault").json()
    assert device(state, "washer")["status"] == "faulted"
    state = client.post("/api/sim/devices/washer/repair").json()
    assert device(state, "washer")["status"] == "off"

    state = client.put("/api/sim/speed", json={"speed": 30}).json()
    assert state["clock"]["speed"] == 30


def test_controller_disabled_breaker(client: TestClient) -> None:
    client.put("/api/sim/controller", json={"enabled": False})
    client.put("/api/sim/capacity", json={"capacity_kw": 2.0})
    client.post("/api/devices/ev_charger/level", json={"level": 1})
    state = client.get("/api/state").json()
    assert state["household"]["breaker_tripped"] is True
    assert state["household"]["total_power_kw"] == 0
    assert state["notifications"][-1]["severity"] == "critical"
    state = client.post("/api/sim/breaker/reset").json()
    assert state["household"]["total_power_kw"] == 0.25


def test_scenarios_and_reset(client: TestClient) -> None:
    scenarios = client.get("/api/sim/scenarios").json()
    assert len(scenarios) == 8
    state = client.post("/api/sim/scenarios/2_kettle_near_capacity").json()
    assert state["clock"]["text"] == "Day 1 15:00"
    assert state["clock"]["paused"] is True
    result = client.post("/api/devices/kettle/level", json={"level": 1}).json()
    assert result["accepted"] is True
    state = client.post("/api/sim/step", json={"minutes": 3}).json()
    assert device(state, "kettle")["status"] == "off"

    state = client.post("/api/sim/reset").json()
    assert state["clock"]["text"] == "Day 1 08:00"
    assert state["household"]["capacity_kw"] == 6.0


def test_clock_runner_advances_time(client: TestClient) -> None:
    client.put("/api/sim/speed", json={"speed": 120})
    client.post("/api/sim/resume")
    time.sleep(0.3)
    minute = client.post("/api/sim/pause").json()["clock"]["minute"]
    assert minute > 480
    time.sleep(0.1)
    assert client.get("/api/state").json()["clock"]["minute"] == minute  # 暫停後不再前進


def test_clock_runner_batches_ticks_and_keeps_speed(client: TestClient) -> None:
    """問題 5 的回歸測試：每 0.1 秒一批 tick、整批只廣播一次，而且速度接近設定值。"""

    class CountingClient:
        def __init__(self) -> None:
            self.messages = 0

        async def send_text(self, message: str) -> None:
            self.messages += 1

    service = client.app.state.service
    counter = CountingClient()
    service.clients.add(counter)
    try:
        client.put("/api/sim/speed", json={"speed": 120})
        sent_before_resume = counter.messages
        client.post("/api/sim/resume")
        time.sleep(1.0)
        minute = client.post("/api/sim/pause").json()["clock"]["minute"]
    finally:
        service.clients.discard(counter)
    advanced = minute - 480
    broadcasts = counter.messages - sent_before_resume - 2  # 扣掉 resume、pause 兩次回應的廣播
    assert 90 <= advanced <= 130  # 約 120 個模擬分鐘
    assert broadcasts <= 15  # 每 0.1 秒最多一次，不是每個 tick 一次


# ---------------------------------------------------------------- WebSocket


def test_websocket_receives_updates(client: TestClient) -> None:
    with client.websocket_connect("/ws") as websocket:
        first = websocket.receive_json()
        assert first["clock"]["minute"] == 480
        client.post("/api/sim/step", json={"minutes": 5})
        update = websocket.receive_json()
        assert update["clock"]["minute"] == 485
