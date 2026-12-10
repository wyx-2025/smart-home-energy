"""第 11 步：資料庫結構、設定讀寫、重開後保存、重置回種子。"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect
from sqlmodel import Session, SQLModel

from app.db import repository
from app.db.database import create_db_engine, upgrade_to_latest
from app.engine.domain import ClimateMode, Device, DeviceClass, Resident, Room, RoutineEntry
from app.engine.engine import Engine
from app.scenarios.loader import load_seed


@pytest.fixture
def db_url(tmp_path: Path) -> str:
    """每個測試一個全新的 SQLite 檔案，並跑完 migration。"""
    url = f"sqlite:///{tmp_path / 'data' / 'test.db'}"
    upgrade_to_latest(url)
    return url


@pytest.fixture
def session(db_url: str) -> Iterator[Session]:
    with Session(create_db_engine(db_url)) as s:
        yield s


def reopen(db_url: str) -> Session:
    """模擬「關掉程式再重開」：建立新的連線與 session。"""
    return Session(create_db_engine(db_url))


def test_migration_creates_all_tables(db_url: str) -> None:
    tables = set(inspect(create_db_engine(db_url)).get_table_names())
    assert {"household", "room", "device", "resident", "routine"} <= tables


def test_migration_matches_models(db_url: str) -> None:
    # 改了 models.py 卻忘了產生 migration 時，這個測試會失敗
    with create_db_engine(db_url).connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), SQLModel.metadata)
    assert diff == []


def test_empty_database_is_seeded(session: Session) -> None:
    assert not repository.has_config(session)
    state = repository.load_state(session)
    seed = load_seed()

    assert repository.has_config(session)
    assert state.household.capacity_kw == 6.0
    assert state.minute == seed.minute
    assert state.devices == seed.devices
    assert state.rooms == seed.rooms
    assert state.residents == seed.residents
    key = lambda e: (e.resident_id, e.minute_of_day)  # noqa: E731
    assert sorted(state.routines, key=key) == sorted(seed.routines, key=key)


def test_state_from_database_runs(session: Session) -> None:
    engine = Engine(repository.load_state(session))
    engine.step(30)
    assert engine.state.total_granted_kw() <= engine.state.household.capacity_kw


def test_room_settings_survive_restart(db_url: str, session: Session) -> None:
    state = repository.load_state(session)
    room = state.rooms["bedroom"]
    room.target_temp_c = 23.0
    room.current_temp_c = 26.4  # 模擬中的即時溫度不應被存進去
    repository.save_room(session, room)
    session.close()

    with reopen(db_url) as again:
        restored = repository.load_state(again).rooms["bedroom"]
    assert restored.target_temp_c == 23.0
    assert restored.current_temp_c == 28.0


def test_reset_returns_to_seed(session: Session) -> None:
    state = repository.load_state(session)
    state.rooms["living"].target_temp_c = 20.0
    repository.save_room(session, state.rooms["living"])
    repository.delete_device(session, "kettle")

    state = repository.reset_to_seed(session)
    assert state.rooms["living"].target_temp_c == 25.0
    assert "kettle" in state.devices
    assert len(state.devices) == 10


def test_save_and_delete_device(db_url: str, session: Session) -> None:
    repository.load_state(session)
    heater = Device(
        id="heater_study",
        name="Study heater",
        room_id="study",
        device_type="heater",
        device_class=DeviceClass.COMFORT,
        level_power_kw=[0.5, 1.0],
        climate_mode=ClimateMode.HEATING,
        level_rates_c_per_min=[0.1, 0.2],
    )
    repository.save_device(session, heater)
    heater.priority = 5
    repository.save_device(session, heater)  # 第二次是更新
    session.close()

    with reopen(db_url) as again:
        saved = repository.load_state(again).devices["heater_study"]
        assert saved.priority == 5
        assert saved.climate_mode is ClimateMode.HEATING
        assert saved.level_power_kw == [0.5, 1.0]
        repository.delete_device(again, "heater_study")
        assert "heater_study" not in repository.load_state(again).devices


def test_new_room_and_resident_with_routines(session: Session) -> None:
    repository.load_state(session)
    repository.save_room(
        session, Room(id="garage", name="Garage", target_temp_c=27.0, current_temp_c=30.0)
    )
    repository.save_resident(session, Resident(id="kim", name="Kim", location="garage"))
    repository.save_routines(
        session, "kim", [RoutineEntry("kim", 9 * 60, "living"), RoutineEntry("kim", 21 * 60, None)]
    )

    state = repository.load_state(session)
    assert state.rooms["garage"].current_temp_c == 30.0
    assert state.residents["kim"].location == "garage"
    kim = sorted((e.minute_of_day, e.location) for e in state.routines if e.resident_id == "kim")
    assert kim == [(540, "living"), (1260, None)]

    repository.delete_resident(session, "kim")
    state = repository.load_state(session)
    assert "kim" not in state.residents
    assert all(e.resident_id != "kim" for e in state.routines)


def test_existing_resident_keeps_start_location(session: Session) -> None:
    state = repository.load_state(session)
    alex = state.residents["alex"]
    alex.name = "Alexander"
    alex.location = "bedroom"  # 模擬中移動過，不應改變起始位置
    repository.save_resident(session, alex)

    restored = repository.load_state(session).residents["alex"]
    assert restored.name == "Alexander"
    assert restored.location == "kitchen"


def test_save_household(session: Session) -> None:
    state = repository.load_state(session)
    state.household.capacity_kw = 7.5
    state.household.outdoor_max_c = 38.0
    repository.save_household(session, state.household)

    household = repository.load_state(session).household
    assert household.capacity_kw == 7.5
    assert household.outdoor_max_c == 38.0


def test_read_config_without_data_fails(session: Session) -> None:
    with pytest.raises(LookupError):
        repository.read_config(session)
