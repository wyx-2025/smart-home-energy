"""資料庫連線與結構遷移：建立 SQLAlchemy engine、用 alembic 把資料表升到最新版。"""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine
from sqlmodel import create_engine

BACKEND_DIR = Path(__file__).resolve().parents[2]  # backend/
MIGRATIONS_DIR = BACKEND_DIR / "migrations"


def create_db_engine(url: str) -> Engine:
    """建立資料庫連線。SQLite 檔案所在的資料夾不存在時會自動建立。"""
    _ensure_sqlite_dir(url)
    # FastAPI 可能在不同執行緒使用同一個連線，SQLite 預設不允許，所以關掉檢查
    return create_engine(url, connect_args={"check_same_thread": False})


def alembic_config(url: str) -> Config:
    """產生指向 backend/migrations 的 alembic 設定，不依賴目前工作目錄。"""
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", url)
    return config


def upgrade_to_latest(url: str) -> None:
    """執行所有尚未套用的 migration（等同指令 `uv run alembic upgrade head`）。"""
    _ensure_sqlite_dir(url)
    command.upgrade(alembic_config(url), "head")


def _ensure_sqlite_dir(url: str) -> None:
    """SQLite 不會自己建資料夾，先建好 data/ 之類的上層目錄。"""
    if url.startswith("sqlite:///") and ":memory:" not in url:
        Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
