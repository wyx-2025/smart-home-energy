# 後端（FastAPI + 模擬引擎）

Smart Home Energy & Comfort Automation 的後端。它是**系統狀態唯一的擁有者**：所有規則（負載管理、溫控、佔用、故障…）都在這裡計算；前端只負責顯示狀態與送出請求。

> 第一次使用、只想把系統跑起來，請看最外層的 [README.md](../README.md)。這份文件說明後端本身的架構、規則、API 與開發方式。

---

## 1. 需求與常用指令

- [uv](https://docs.astral.sh/uv/)（會自動準備 Python 3.12 以上）
- 套件：FastAPI、uvicorn、SQLModel（SQLite）、alembic、pydantic-settings；開發用 pytest、httpx2、ruff（列在 `pyproject.toml`，版本鎖在 `uv.lock`）

以下指令都在 `backend/` 資料夾執行：

```bash
uv sync                                  # 建立虛擬環境並安裝套件（第一次、或 pyproject.toml 改過時）
uv run uvicorn app.main:app --reload     # 啟動（--reload：存檔後自動重啟，開發用）
uv run pytest                            # 執行全部測試
uv run pytest tests/engine -q            # 只跑某個資料夾的測試
uv run ruff check .                      # 程式碼檢查
uv run ruff format .                     # 自動排版
uv run alembic upgrade head              # 手動升級資料庫結構（啟動時也會自動做）
```

啟動後：

| 網址 | 內容 |
|---|---|
| http://127.0.0.1:8000 | 前端網頁（已執行 `flutter build web` 時）；否則是一段提示文字 |
| http://127.0.0.1:8000/docs | 自動產生的 API 文件（Swagger UI），可以直接送請求測試 |
| http://127.0.0.1:8000/health | 健康檢查，回傳 `{"status": "ok"}` |
| ws://127.0.0.1:8000/ws | WebSocket：即時狀態推送 |

## 2. 設定（環境變數）

可以用環境變數，或在 `backend/.env` 檔案裡設定（名稱都要加 `SMARTHOME_` 前綴）：

| 變數 | 預設值 | 說明 |
|---|---|---|
| `SMARTHOME_DATABASE_URL` | `sqlite:///./data/smarthome.db` | SQLite 檔案位置（相對於 `backend/`）。測試時可指向暫存檔，例如 `sqlite:////tmp/test.db` |
| `SMARTHOME_WEB_DIR` | `../frontend/build/web` | 前端建置輸出的資料夾；找得到 `index.html` 就在 `/` 提供網頁 |
| `SMARTHOME_CORS_ORIGINS` | `["*"]` | 允許哪些網址的前端呼叫 API（開發模式前端跑在別的 port，需要允許） |
| `SMARTHOME_DEBUG` | `false` | FastAPI 除錯模式 |

`.env` 範例：

```env
SMARTHOME_DATABASE_URL=sqlite:///./data/my-test.db
```

## 3. 架構

```text
backend/
├── app/
│   ├── main.py          進入點：建立 FastAPI、掛上路由、錯誤轉換、提供前端網頁
│   ├── config.py        設定（環境變數 / .env）
│   ├── api/             路由層：HTTP / WebSocket → 服務層，不放商業邏輯
│   ├── services/        服務層：唯一持有引擎；並行鎖、時鐘執行器、WebSocket 廣播
│   ├── engine/          模擬引擎：純 Python，不依賴 Web 與資料庫，可單獨測試
│   ├── db/              資料庫層：SQLite 資料表與讀寫（只存設定）
│   ├── schemas/         API 的請求 / 回應格式（pydantic）
│   └── scenarios/       種子家庭 seed.json 與 8 個測試情境 presets/*.json
├── migrations/          alembic 資料庫結構遷移
├── data/                SQLite 資料庫檔案（執行時自動建立，不進版控）
└── tests/               pytest 測試（engine / db / scenarios / api）
```

### 3.1 一個請求怎麼流過系統

```text
瀏覽器 ──REST──▶ api/（檢查格式）──▶ services/SimulationService
                                          │ 1. 上鎖
                                          │ 2. 呼叫 engine 的指令（規則都在這裡）
                                          │ 3. 是設定變更就寫回 db/
                                          │ 4. 廣播新狀態
瀏覽器 ◀──WebSocket /ws── StateOut JSON ◀─┘
```

- 引擎拒絕的輸入（`DomainError`）→ HTTP **400**，訊息放在 `detail`；找不到 id（`NotFoundError`）→ **404**；格式錯誤（pydantic 檢查）→ **422**。被拒絕時不寫資料庫、狀態不變。
- 時鐘執行器：時鐘沒暫停時，每 0.1 秒醒來一次，依「經過的真實時間 × 速度」執行該跑的 tick（不足一個 tick 的部分累積到下一次），整批跑完只廣播一次。

### 3.2 模擬引擎各模組（對應提案章節）

| 檔案 | 負責 | 提案 |
|---|---|---|
| `engine/domain.py` | 資料結構：Household、Room、Device、Resident、RoutineEntry、PriorityHold、Schedule；`DomainError` | 5.3 |
| `engine/state.py` | `SimulationState`：某一刻的完整狀態（時間、設定、佇列、通知、紀錄…） | 5.1 |
| `engine/engine.py` | `Engine`：每個 tick 的固定順序，以及住戶 / 面板的所有指令 | 6.1 |
| `engine/scheduler.py` | 計時器：作息移動、排程啟動、保留開始 / 結束、空房寬限、運轉結束 | 5.1 |
| `engine/climate.py` | 室外溫度曲線、室溫更新 | 6.5、6.6 |
| `engine/thermostat.py` | 恆溫器：決定冷暖氣想要的檔位 | 6.5 |
| `engine/occupancy.py` | 佔用狀態：有人 / 寬限中 / 沒人、優先保留 | 6.7 |
| `engine/load_manager.py` | 負載管理器：決定每台裝置實際拿到幾檔、超載處理、中斷 | 5.2、6.3、6.9、6.10 |
| `engine/status.py` | 由想要檔位 d 與批准檔位 g 推導裝置狀態 | 6.2 |
| `engine/events.py` | 警告、通知、決策紀錄 | 6.8 |

### 3.3 什麼存資料庫、什麼只在記憶體

| 存進 SQLite（重開還在） | 只在記憶體（重開後重新開始） |
|---|---|
| 資料表 `household`、`room`、`device`、`resident`、`routine`：容量、室外曲線、房間、裝置規格、住戶、作息 | 時鐘、室溫、室外溫度模式、裝置的想要 / 批准檔位、佇列、保留、排程、故障、警告、通知、決策紀錄、控制器與總開關狀態 |

- 啟動時：自動升級資料庫結構；資料庫是空的就寫入 `scenarios/seed.json`（種子家庭），再從設定建立引擎（時鐘暫停在 Day 1 08:00）。
- **重置**（`POST /api/sim/reset`）：資料庫設定改回種子，引擎重建。
- **載入情境**（`POST /api/sim/scenarios/{name}`）：只換掉記憶體中的引擎，**不改資料庫**。
- 修改 `app/db/models.py` 後：`uv run alembic revision --autogenerate -m "說明"` 產生新的 migration。

## 4. 行為規格（實作內容）

### 4.1 模擬時間（6.1）

1 tick = 1 模擬分鐘，沒有亂數。每個 tick 固定依序：

1. 時鐘 +1 分鐘（運轉中的可延後 / 即時裝置剩餘時間 −1）
2. 觸發到期的計時器：作息移動、排程啟動、保留開始 / 結束、空房寬限到期、運轉結束
3. 更新室外溫度
4. 用**上一次分配**的批准檔位更新室溫
5. 重新計算恆溫器需求
6. 執行負載管理器
7. 更新警告、通知與決策紀錄，廣播新狀態

住戶與面板的指令在收到時立即處理（即使時鐘暫停），處理完也會重新分配。

### 4.2 裝置類別與狀態（6.2）

每台裝置有兩個檔位：**想要檔位 d**（住戶、恆溫器或排程設定）與**批准檔位 g**（只有負載管理器能設定）。

| 狀態 | 條件 | 適用 |
|---|---|---|
| 關閉 Off | d = 0 | 全部 |
| 待機 Idle | 已開啟，但室溫在目標範圍內，所以 d = 0 | 舒適型 |
| 運轉中 Running | g = d > 0 | 全部 |
| 降檔 Throttled | 0 < g < d | 舒適型 |
| 暫停供電 Suspended | d > 0、g = 0 | 舒適型 |
| 排隊中 Deferred | d > 0、g = 0、在佇列中 | 可延後型 |
| 故障 Faulted | 被注入故障；g = 0；忽略請求 | 全部 |

- 即時型（on-demand）被拒絕是一個**事件**不是狀態：裝置維持關閉，並發出通知。
- 可延後型 / 即時型跑完運轉時間後回到關閉；正在運轉的這兩類稱為「已承諾（committed）」。

### 4.3 分配規則（6.3）

每次分配都從「全部 0 kW」開始，依下列步驟，在剩餘容量 C − Σg 內給電：

1. 必要裝置：給滿
2. 已承諾的裝置：給滿（不會被這個流程削減，例外見 4.7）
3. 有效有人房間的舒適型裝置：先給最低檔
4. 新的即時型請求：依請求順序，全給或拒絕
5. 被下令「立即執行」的排隊裝置：依下令順序給滿；放不下就留在佇列，命令保留到之後有電
6. 有效有人房間的舒適型裝置：每輪每台加一檔，直到加不上去
7. 佇列中的可延後裝置：依佇列順序啟動；排第一的放不下，後面的就不啟動
8. 沒人房間的舒適型裝置：從 0 開始每輪每台加一檔，直到加不上去

同一步驟內的排序：①房內實際人數（多者先）②室溫與目標的差距（大者先）③裝置優先權（高者先）④裝置 ID（字母順序）。

**替 Idle 的冷暖氣保留電力**：有效有人房間裡已開啟、但恆溫器暫時關著（Idle）的冷暖氣，幾分鐘內就會再開機。為了不讓長時間的裝置趁這一分鐘啟動、之後一直占住電，第 4、5 步啟動新裝置時替它們保留最低檔，第 7 步保留「待機檔位」（維持目標所需的檔位，見 4.5）。保留的電不給任何裝置，只限制新裝置能不能啟動（`load_manager.standby_reserves`）。

分配完後和上一次比較，把每一次「降低」歸因到觸發這次重新分配的事件，寫進通知與決策紀錄。

### 4.4 延後佇列（6.4）

- 可延後裝置要求啟動但沒拿到電 → 加到佇列最後面。
- 住戶可以：移到最前面（`/front`）、立即執行（`/run-now`，對應 4.3 第 5 步）、取消（`DELETE`）。
- 裝置會一直排隊，直到啟動、取消、故障或被刪除；沒有自動逾時。

### 4.5 溫控（6.5、6.6）

- 室溫：T(t+1) = T(t) + k·(T室外 − T(t)) + Σ s·r(g)。k 是房間散熱係數（預設 0.02 / 分鐘），冷氣 s = −1、暖氣 s = +1，r(g) 是該檔位每分鐘改變的溫度（冷氣預設 0.1 / 0.2 / 0.3 °C）。
  例：室外 35 °C、冷氣被降到低檔，房間會穩定在 35 − 0.1 / 0.02 = 30 °C。
- 恆溫器：冷氣誤差 e = T − T目標（暖氣 e = T目標 − T）。e ≥ 0.5 開、e ≤ −0.5 關，中間維持原狀。開著時選「速率 r ≥ 需求速率 q」的最低檔（都不夠就最高檔）：冷氣 q = k·(T室外 − T) + max(e, 0)/τ，暖氣 q = k·(T − T室外) + max(e, 0)/τ，τ = 10 分鐘。第一項抵銷室外漏熱，所以炎熱天氣房間也能回到目標，並在 24.5–25.5 °C 之間開開關關（目標 25 °C 時）。
- 待機檔位：Idle 時維持目標所需的檔位（r ≥ k·(T室外 − T目標) 的最低檔；室外比目標涼時為 0），分配時用來保留電力（4.3）。
- 每個房間最多一台暖氣和一台冷氣；目標溫度 16–30 °C。
- 室外溫度（曲線模式）：T(t) = (Tmax + Tmin)/2 + (Tmax − Tmin)/2 · cos(2π(t − 840)/1440)，t 是當天第幾分鐘，下午 2 點最高、凌晨 2 點最低。面板釘選溫度會切成手動模式，直到恢復曲線；重置會回到種子的曲線。

### 4.6 佔用、作息與保留（6.7）

- 房間三種狀態：**有人**（至少一位住戶在）、**寬限中**（沒人但 5 分鐘計時中）、**沒人**（計時結束）。最後一人 t 分離開，t + 5 分變成沒人；有人回來就取消計時。
- **有效有人** = 有人、寬限中，或有生效中的優先保留。分配規則用有效有人；排序時的人數用實際人數。
- 作息：住戶依每日作息移動；手動移動只覆蓋到該住戶的下一筆作息。移動立即生效並重新分配。
- 保留：結束必須晚於開始；一個房間最多一個保留，新的會取代舊的（生效中的舊保留視為現在結束，新保留還沒開始時空房進入寬限）；取消立即結束；保留結束時房間若沒人，從結束時間開始 5 分鐘寬限。
- 佔用不會直接關掉冷暖氣，只改變它在分配順序中的位置。

### 4.7 警告、通知與例外（6.8、6.9、6.10）

**警告**（會出現也會消失）：
- 高負載：Σg ≥ 0.9C 出現，Σg < 0.85C 才解除
- 負載管理中：有任何裝置是降檔、暫停供電或排隊中
- 超載（嚴重）：Σg > C（只會在下面的例外情況發生）

**通知**（一次性事件）：請求被拒絕；裝置被中斷、故障或修復；排程啟動被略過；某次由事件觸發的分配降低了冷暖氣的檔位（只因溫度變化的 tick 造成的降檔只寫決策紀錄 `lower_climate`，不發通知，避免同一則通知每幾分鐘重複）。通知會寫出受影響的裝置 / 房間與原因。所有警告、通知與自動決策都寫進決策紀錄。

**例外狀況**：
- **故障**：不給電、忽略請求、立即重新分配。已承諾的裝置失去剩餘運轉；排隊中的離開佇列；故障裝置的排程啟動會被略過；修復後回到關閉。
- **容量低於必要 + 已承諾負載**：依優先權由低到高（同優先權則最晚啟動的先）中斷「可中斷」的已承諾裝置，直到放得下。被中斷的可延後裝置帶著剩餘時間回到佇列最前面；即時裝置回到關閉；不可中斷的永遠不中斷。
- **必要 + 不可中斷負載仍超過容量**：其他裝置都不給電，出現「超載」警告（控制器開啟時不模擬跳電）。
- **執行中修改設定**：在下一次分配生效。刪除裝置會移出佇列並釋放電力；修改功率表立即採用；房間還有裝置、住戶或作息時拒絕刪除。
- **控制器關閉（比較模式）**：所有裝置直接拿到想要的檔位；Σg > C 時**總開關跳脫**，全部斷電並發出嚴重通知。在面板重設總開關後，必要裝置恢復，其他裝置回到關閉；重新開啟控制器恢復正常分配。

**會被拒絕的輸入**（HTTP 400 / 422）：容量 ≤ 0；目標溫度不在 16–30 °C；保留結束不晚於開始；對不在佇列的裝置下「立即執行」；以及各種格式錯誤（時間不是 HH:MM、檔位為負數等）。

## 5. API

完整參數與範例請看 http://127.0.0.1:8000/docs。大多數會改變狀態的端點都直接回傳最新的完整狀態 `StateOut`。

### 監看（monitoring）

| 方法 | 路徑 | 說明 |
|---|---|---|
| GET | `/api/state` | 完整即時狀態 `StateOut` |
| GET | `/api/notifications?after_id=0` | 編號大於 after_id 的通知 |
| GET | `/api/log?limit=100` | 決策紀錄（最新在前，最多 1000 筆） |
| WS | `/ws` | 連上先收到一份 `StateOut`，之後每次狀態改變都會再收到一份 |

`StateOut` 內容：`clock`（時間、是否暫停、速度）、`household`（容量、總用電、負載比、室外溫度與模式、控制器、總開關）、`rooms`、`devices`、`residents`、`deferred_queue`、`schedules`、`warnings`、`notifications`（最近 20 則）。

### 設定（configuration，會存進資料庫）

| 方法 | 路徑 | 說明 |
|---|---|---|
| PUT | `/api/household` | 容量與室外溫度曲線（最低 / 最高） |
| PUT / DELETE | `/api/rooms/{id}` | 新增或修改 / 刪除房間 |
| PUT / DELETE | `/api/devices/{id}` | 新增或修改 / 刪除裝置 |
| PUT / DELETE | `/api/residents/{id}` | 新增或修改 / 刪除住戶 |
| PUT | `/api/residents/{id}/routine` | 整份取代某住戶的作息 |

### 住戶操作（resident actions）

| 方法 | 路徑 | 說明 |
|---|---|---|
| POST | `/api/devices/{id}/level` | 開關或調檔位（`{"level": 0}` = 關），回傳是否核准 / 排隊 / 被拒 |
| POST | `/api/queue/{id}/front` | 移到佇列最前面 |
| POST | `/api/queue/{id}/run-now` | 立即執行（回傳是否真的啟動） |
| DELETE | `/api/queue/{id}` | 取消排隊 |
| PUT / DELETE | `/api/rooms/{id}/hold` | 設定（`start` 可省略、`end` 必填，HH:MM）/ 取消優先保留 |
| POST | `/api/schedules` | 排程啟動（`device_id`、`at`、`level`） |
| DELETE | `/api/schedules/{id}` | 刪除排程 |

### 模擬面板（simulation panel，不存資料庫，重置除外）

| 方法 | 路徑 | 說明 |
|---|---|---|
| POST | `/api/sim/pause`、`/api/sim/resume` | 暫停 / 繼續時鐘 |
| POST | `/api/sim/step` | 前進 N 分鐘（`{"minutes": 1–1440}`） |
| PUT | `/api/sim/speed` | 速度：每秒幾個模擬分鐘（0 < speed ≤ 120） |
| PUT / DELETE | `/api/sim/outdoor` | 釘選室外溫度（−30–50 °C）/ 恢復每日曲線 |
| POST | `/api/sim/residents/{id}/move` | 移動住戶（`{"location": null}` = 出門） |
| POST | `/api/sim/devices/{id}/fault`、`/repair` | 注入故障 / 修復 |
| PUT | `/api/sim/capacity` | 臨時調整容量 |
| PUT | `/api/sim/controller` | 開關負載控制器（`{"enabled": false}` = 比較模式） |
| POST | `/api/sim/breaker/reset` | 重設總開關 |
| GET | `/api/sim/scenarios` | 列出 8 個測試情境 |
| POST | `/api/sim/scenarios/{name}` | 載入情境（時鐘暫停） |
| POST | `/api/sim/reset` | 重置回種子家庭（會改寫資料庫設定） |

## 6. 種子資料與測試情境

- `app/scenarios/seed.json`：種子家庭（容量、室外曲線、4 個房間、10 台裝置、2 位住戶與作息）。內容與說明見最外層 [README 的 6.1](../README.md#61-seed-household)。
- `app/scenarios/presets/*.json`：8 個測試情境。每個情境從種子出發，覆寫部分初始值，再依序執行 `setup` 指令（就像 TA 先在面板按好的按鈕）：

```jsonc
{
  "name": "2_kettle_near_capacity",           // 必須和檔名相同
  "title": "...", "description": "...",       // 顯示在模擬面板
  "start_time": "15:00",                      // 模擬開始時間
  "household": {"capacity_kw": 6.0, "outdoor_manual_c": 35},
  "rooms": {"living": {"current_temp_c": 31}},
  "residents": {"alex": "living", "sam": null},  // null = 出門
  "setup": [{"action": "request", "device": "ac_living", "level": 3}]
}
```

`setup` 支援的 action：`request`、`move`、`set_capacity`、`pin_outdoor`、`set_hold`、`inject_fault`、`set_controller`、`schedule`（定義在 `presets.py` 的 `ACTIONS`）。新增情境只要放一個新的 JSON 檔，模擬面板就會自動列出。

## 7. 測試

```bash
uv run pytest            # 全部（約 200 個，幾秒鐘跑完）
```

| 資料夾 | 測什麼 |
|---|---|
| `tests/engine/` | 模擬引擎：領域模型、時鐘順序、氣候、恆溫器、佔用、分配規則、佇列與中斷、故障、警告與通知、執行中修改設定 |
| `tests/db/` | 設定寫入 / 讀出 SQLite、重置回種子 |
| `tests/scenarios/` | 種子家庭與 8 個情境都能載入；照每個情境的說明操作後，得到預期的結果 |
| `tests/api/` | 每個 REST 端點、錯誤碼、WebSocket 推送、提供前端網頁 |

每個測試都用獨立的暫存資料庫（`tests/conftest.py`），不會動到 `data/smarthome.db`。
