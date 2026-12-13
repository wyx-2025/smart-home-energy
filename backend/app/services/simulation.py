"""SimulationService：整個後端唯一持有引擎的地方（提案 5.1「後端是狀態的唯一擁有者」）。

負責四件事：
1. 並行控制：HTTP 請求、時鐘執行器可能同時想改引擎，用 asyncio.Lock 一次只讓一個進來
2. 時鐘執行器：沒有暫停時，每 0.1 秒依速度執行該跑的 tick，整批跑完廣播一次
3. 廣播：每次狀態改變後，把 StateOut 推給所有 WebSocket 連線（tick 第 7 步）
4. 資料庫同步：設定變更寫回 SQLite；重置時回到種子
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Callable
from typing import TypeVar

from fastapi import WebSocket
from sqlalchemy import Engine as DbEngine
from sqlmodel import Session

from app.db import repository
from app.db.database import create_db_engine, upgrade_to_latest
from app.engine.engine import Engine
from app.scenarios.presets import load_scenario
from app.schemas.state import state_out

T = TypeVar("T")

FRAME_SECONDS = 0.1  # 時鐘執行器每隔多久醒來一次：執行這段時間該跑的 tick，然後廣播一次
MAX_TICKS_PER_FRAME = 120  # 伺服器卡住後醒來時，最多補跑這麼多 tick，避免一次跳太多


class SimulationService:
    """包住引擎，提供「上鎖執行指令 → 廣播」的統一入口。"""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        self.db: DbEngine | None = None
        self.engine: Engine | None = None
        self.lock = asyncio.Lock()
        self.clients: set[WebSocket] = set()
        self._clock_task: asyncio.Task[None] | None = None

    # ------------------------------------------------------------ 啟動與關閉

    async def start(self) -> None:
        """伺服器啟動時：升級資料庫、從設定建立引擎、啟動時鐘執行器。"""
        upgrade_to_latest(self.database_url)
        self.db = create_db_engine(self.database_url)
        with self.session() as session:
            self.engine = Engine(repository.load_state(session))
        self._clock_task = asyncio.create_task(self._run_clock())

    async def stop(self) -> None:
        """伺服器關閉時：停止時鐘執行器、關閉資料庫連線。"""
        if self._clock_task is not None:
            self._clock_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._clock_task
        if self.db is not None:
            self.db.dispose()

    def session(self) -> Session:
        """開一個資料庫 session，用 with 包起來會自動關閉。"""
        assert self.db is not None, "service 尚未啟動"
        return Session(self.db)

    # ------------------------------------------------------------ 執行指令

    async def execute(
        self,
        command: Callable[[Engine], T],
        persist: Callable[[Session, Engine], None] | None = None,
    ) -> T:
        """上鎖後執行一個引擎指令，成功就（選擇性）寫回資料庫，再廣播新狀態。

        command 拋出 DomainError 時不會寫資料庫也不廣播，錯誤交給 API 層轉成 HTTP 錯誤。
        """
        async with self.lock:
            engine = self._require_engine()
            result = command(engine)
            if persist is not None:
                with self.session() as session:
                    persist(session, engine)
        await self.broadcast()
        return result

    async def read(self, query: Callable[[Engine], T]) -> T:
        """上鎖後讀取（不改狀態、不廣播），避免讀到 tick 做到一半的資料。"""
        async with self.lock:
            return query(self._require_engine())

    async def reset(self) -> None:
        """重置：設定回到種子，引擎重新建立（時鐘暫停）。"""
        async with self.lock:
            with self.session() as session:
                self.engine = Engine(repository.reset_to_seed(session))
        await self.broadcast()

    async def load_scenario(self, name: str) -> None:
        """載入測試情境（提案 6.11）。只換掉執行中的引擎，不改資料庫裡的設定。"""
        async with self.lock:
            self.engine = load_scenario(name)
        await self.broadcast()

    def _require_engine(self) -> Engine:
        assert self.engine is not None, "service 尚未啟動"
        return self.engine

    # ------------------------------------------------------------ 時鐘執行器

    async def _run_clock(self) -> None:
        """背景迴圈：每 FRAME_SECONDS 秒依「經過的真實時間 × 速度」執行該跑的 tick，整批只廣播一次。

        依真實經過時間計算，所以處理與廣播花的時間不會讓時鐘越跑越慢；
        不足一個 tick 的部分（例如速度 0.5）累積到下一個 frame。
        """
        loop = asyncio.get_running_loop()
        last = loop.time()
        carry = 0.0  # 累積中、還不到一個 tick 的模擬分鐘
        seen: Engine | None = None  # 上一個 frame 的引擎；重置或載入情境後歸零重算
        while True:
            await asyncio.sleep(FRAME_SECONDS)
            now = loop.time()
            elapsed, last = now - last, now
            engine = self.engine
            if engine is None or engine.clock.paused or engine is not seen:
                seen, carry = engine, 0.0
                continue
            carry += elapsed * engine.clock.speed
            ticks = int(carry)
            if ticks == 0:
                continue
            carry = carry - ticks if ticks <= MAX_TICKS_PER_FRAME else 0.0
            async with self.lock:
                # 等待期間可能被暫停、重置或載入情境，拿到鎖後再確認一次
                if self.engine is not engine or engine.clock.paused:
                    continue
                engine.step(min(ticks, MAX_TICKS_PER_FRAME))
            await self.broadcast()

    # ------------------------------------------------------------ WebSocket 廣播

    async def connect(self, websocket: WebSocket) -> None:
        """接受 WebSocket 連線，並先送一次完整狀態。"""
        await websocket.accept()
        self.clients.add(websocket)
        await websocket.send_text(await self.read(lambda e: state_out(e).model_dump_json()))

    def disconnect(self, websocket: WebSocket) -> None:
        self.clients.discard(websocket)

    async def broadcast(self) -> None:
        """把目前狀態送給所有連線；送不出去的連線直接移除。"""
        if not self.clients:
            return
        message = await self.read(lambda e: state_out(e).model_dump_json())
        for websocket in list(self.clients):
            try:
                await websocket.send_text(message)
            except Exception:  # 連線已斷：瀏覽器關掉分頁等
                self.disconnect(websocket)
