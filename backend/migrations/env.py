"""alembic 執行環境：告訴 alembic 要連哪個資料庫、資料表定義在哪裡。"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool
from sqlmodel import SQLModel

import app.db.models  # noqa: F401  匯入後資料表才會註冊到 SQLModel.metadata
from app.config import settings

config = context.config

# 程式內呼叫（upgrade_to_latest）會先設定網址；從命令列執行時才用 settings 的預設值
if not config.get_main_option("sqlalchemy.url"):
    config.set_main_option("sqlalchemy.url", settings.database_url)

if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

# autogenerate 會拿這份定義和資料庫比較，產生差異
target_metadata = SQLModel.metadata


def run_migrations_offline() -> None:
    """離線模式：只輸出 SQL 文字，不真的連資料庫。"""
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """一般模式：連上資料庫並執行 migration。"""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        # render_as_batch：SQLite 不支援大部分 ALTER TABLE，改用「建新表再複製」的方式
        context.configure(
            connection=connection, target_metadata=target_metadata, render_as_batch=True
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
