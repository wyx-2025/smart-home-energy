"""繁體中文 Windows（系統編碼 cp950）也要能啟動。

alembic 與 logging.config.fileConfig 用「系統預設編碼」讀 alembic.ini；Linux / macOS 是 UTF-8，
繁體中文 Windows 是 cp950。這裡把預設編碼換成 cp950 再跑一次真正的啟動遷移，
在任何作業系統上都能抓到「設定檔含非 ASCII 字元」的問題。
"""

from __future__ import annotations

import configparser
from pathlib import Path

import pytest

from app.config import Settings
from app.db.database import BACKEND_DIR, upgrade_to_latest


def test_startup_migration_works_with_big5_windows_locale(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    original_read = configparser.RawConfigParser.read

    def read_as_cp950(self, filenames, encoding=None):
        if encoding in (None, "locale"):
            encoding = "cp950"
        return original_read(self, filenames, encoding=encoding)

    monkeypatch.setattr(configparser.RawConfigParser, "read", read_as_cp950)
    upgrade_to_latest(f"sqlite:///{tmp_path / 'smarthome.db'}")
    assert (tmp_path / "smarthome.db").exists()


def test_alembic_ini_is_ascii() -> None:
    assert (BACKEND_DIR / "alembic.ini").read_bytes().isascii()


def test_env_file_is_read_as_utf8(tmp_path: Path) -> None:
    assert Settings.model_config["env_file_encoding"] == "utf-8"
    env = tmp_path / ".env"
    env.write_text("# 中文註解\nSMARTHOME_DEBUG=true\n", encoding="utf-8")
    assert Settings(_env_file=env).debug is True
