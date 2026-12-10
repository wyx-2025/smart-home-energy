# smart-home-energy

A web-based Smart Home Energy & Comfort Automation System. The system can help users configure and monitor a smart home, while responding to changing conditions, events, and limited power resources.

## 專案結構

```text
backend/     FastAPI 後端與模擬引擎（Python）
  app/
    api/        路由層：HTTP → 服務層
    services/   持有引擎、時鐘執行器、WebSocket 廣播
    engine/     純 Python 模擬引擎（不依賴 Web 層）
    db/         SQLite 設定儲存
    schemas/    API 請求 / 回應模型
    scenarios/  種子資料與情境預設
  migrations/  alembic 資料庫結構遷移
  tests/       pytest 測試
frontend/    Flutter Web 前端（之後加入）
docs/        規格文件與測試指南（之後加入）
```

## How to Run（後端）

需求：Python 3.12 以上、[uv](https://docs.astral.sh/uv/getting-started/installation/)。

```bash
cd backend
uv sync                                  # 建立虛擬環境並安裝套件
uv run pytest                            # 執行測試
uv run alembic upgrade head              # 建立 / 升級 SQLite 資料庫（backend/data/smarthome.db）
uv run uvicorn app.main:app --reload     # 啟動後端
```

啟動後開啟：

- API 文件（也可當測試介面）：http://127.0.0.1:8000/docs
- 健康檢查：http://127.0.0.1:8000/health

程式碼檢查：`uv run ruff check .`、`uv run ruff format .`

修改 `app/db/models.py` 後，用 `uv run alembic revision --autogenerate -m "說明"` 產生新的 migration。
