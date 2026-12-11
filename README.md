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
frontend/    Flutter Web 前端（Dart）
  lib/
    core/       共用：資料模型、API / WebSocket、狀態、共用元件
    features/   三個主要畫面：監看、設定、模擬面板
  test/        flutter 測試
docs/        規格文件與測試指南（之後加入）
```

## 快速開始（一個網址看到整個系統）

需求：Python 3.12 以上、[uv](https://docs.astral.sh/uv/getting-started/installation/)、Flutter 3.50 以上、Chrome。

```bash
# 1. 建置前端網頁（第一次、或前端程式改過時）
cd frontend
flutter pub get
flutter build web --no-web-resources-cdn
cd ..

# 2. 啟動後端（會同時提供剛剛建置好的網頁）
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app
```

打開 http://127.0.0.1:8000 就是前端畫面（監看 / 設定 / 模擬面板）；API 文件在 http://127.0.0.1:8000/docs。

- `--no-web-resources-cdn`：把 Flutter 的繪圖引擎一起打包，沒有網路也能開。
- 還沒建置前端時打開 http://127.0.0.1:8000，會看到一段提示文字，後端 API 照常可用。
- 想給同一個區網的其他電腦看：`uv run uvicorn app.main:app --host 0.0.0.0`，再用 `http://<這台電腦的 IP>:8000` 打開。前端會自動連到提供網頁的那台後端。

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
- 即時狀態：http://127.0.0.1:8000/api/state（WebSocket：`ws://127.0.0.1:8000/ws`）

API 分成四組（詳細參數見 /docs）：

| 分組 | 路徑 | 用途 |
|---|---|---|
| monitoring | `GET /api/state`、`/api/notifications`、`/api/log` | 即時狀態、通知、決策紀錄 |
| configuration | `PUT/DELETE /api/rooms/{id}`、`/api/devices/{id}`、`/api/residents/{id}`，`PUT /api/household` | 設定（會存進 SQLite） |
| resident actions | `POST /api/devices/{id}/level`、`/api/queue/...`、`/api/rooms/{id}/hold`、`/api/schedules` | 住戶操作 |
| simulation panel | `/api/sim/...` | 時鐘、室外溫度、故障、容量、控制器、情境、重置 |

程式碼檢查：`uv run ruff check .`、`uv run ruff format .`

修改 `app/db/models.py` 後，用 `uv run alembic revision --autogenerate -m "說明"` 產生新的 migration。

## How to Run（前端，開發模式）

修改前端時用這個方式，存檔後可以熱重載。需求：Flutter 3.50 以上、Chrome。先依上面步驟啟動後端，再開另一個終端機：

```bash
cd frontend
flutter pub get          # 下載套件
flutter test             # 執行測試
flutter run -d chrome    # 用 Chrome 打開前端
```

更多說明見 [frontend/README.md](frontend/README.md)。
