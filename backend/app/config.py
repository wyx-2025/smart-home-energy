"""應用程式設定：可用環境變數或 backend/.env 覆寫預設值。"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """全域設定。環境變數需加上 SMARTHOME_ 前綴，例如 SMARTHOME_DEBUG=true。"""

    # .env 一律用 UTF-8 讀取，不受作業系統語系影響（繁體中文 Windows 預設是 cp950）
    model_config = SettingsConfigDict(
        env_prefix="SMARTHOME_", env_file=".env", env_file_encoding="utf-8"
    )

    app_name: str = "Smart Home Energy & Comfort Automation"
    debug: bool = False
    # SQLite 檔案位置（相對於啟動時所在的 backend/ 資料夾）
    database_url: str = "sqlite:///./data/smarthome.db"
    # 允許哪些網址的前端呼叫 API（CORS）；"*" = 全部，開發時最方便
    cors_origins: list[str] = ["*"]
    # flutter build web 的輸出資料夾；存在時由後端直接提供網頁（同一個網址）
    web_dir: str = "../frontend/build/web"


# 整個程式共用同一份設定
settings = Settings()
