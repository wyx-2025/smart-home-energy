"""應用程式設定：可用環境變數或 backend/.env 覆寫預設值。"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """全域設定。環境變數需加上 SMARTHOME_ 前綴，例如 SMARTHOME_DEBUG=true。"""

    model_config = SettingsConfigDict(env_prefix="SMARTHOME_", env_file=".env")

    app_name: str = "Smart Home Energy & Comfort Automation"
    debug: bool = False
    # SQLite 檔案位置（第 11 步才會用到）
    database_url: str = "sqlite:///./data/smarthome.db"


# 整個程式共用同一份設定
settings = Settings()
