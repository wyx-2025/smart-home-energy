# 前端（Flutter Web）

Smart Home Energy & Comfort Automation 的瀏覽器介面。前端**不做任何規則計算**：它顯示後端推來的狀態，並把使用者的操作送給後端。

> 第一次使用、只想把系統跑起來，請看最外層的 [README.md](../README.md)。這份文件說明前端的畫面、架構與開發方式。

---

## 1. 需求與常用指令

- Flutter 3.50 以上（內含 Dart 3.14 以上），用 `flutter --version` 確認
- Chrome（開發模式用）
- 套件（列在 `pubspec.yaml`）：

| 套件 | 用途 |
|---|---|
| `material_ui` | Material 介面元件（Flutter 3.50 起從 SDK 拆成獨立套件，所以 import 寫 `package:material_ui/material_ui.dart`） |
| `flutter_riverpod` | 狀態管理：全 App 共用的連線與後端狀態 |
| `go_router` | 網址與畫面的對應（`/#/dashboard`、`/#/config`、`/#/simulation`） |
| `http` | 呼叫後端 REST API |
| `web_socket_channel` | 接收後端 WebSocket 即時狀態 |
| `fl_chart` | 用電與室溫歷史圖表 |
| `intl` | 數字格式 |
| `mocktail`（開發用） | 測試時建立假物件 |

以下指令都在 `frontend/` 資料夾執行：

```bash
flutter pub get                            # 下載套件（第一次、或 pubspec.yaml 改過時）
flutter analyze                            # 靜態檢查
flutter test                               # 執行全部測試
flutter run -d chrome                      # 開發模式：用 Chrome 打開，存檔後按 r 熱重載
flutter build web --no-web-resources-cdn   # 建置正式版到 build/web/，由後端提供
```

## 2. 開發模式（邊改邊看）

修改前端時不需要每次重新建置，開兩個終端機：

```bash
# 終端機 1：後端
cd backend
uv run uvicorn app.main:app --reload

# 終端機 2：前端
cd frontend
flutter run -d chrome
```

Flutter 會自動開一個 Chrome 視窗。改完程式在終端機 2 按 `r`（熱重載）或 `R`（重新啟動）。

## 3. 後端位址怎麼決定（`lib/core/config.dart`）

依序判斷，先符合的為準：

1. 有用 `--dart-define=API_BASE=...` 指定，就用它，例如
   `flutter run -d chrome --dart-define=API_BASE=http://192.168.0.10:8000`
2. **建置版**（`flutter build web`，由後端提供網頁）：用網頁本身的網址，所以前後端永遠是同一台。
3. **開發模式**（`flutter run`）：`http://127.0.0.1:8000`。

WebSocket 網址由 REST 網址推算：`http` → `ws`、`https` → `wss`，再接上 `/ws`。

## 4. 三個畫面

畫面上方是標題列，右上角有模擬時鐘和連線燈（綠色「已連線」/ 紅色「已斷線」，斷線會每 2 秒自動重連）。視窗寬度 ≥ 700 px 時導覽列在左邊，比較窄（手機）時改到下方。

### 4.1 監看儀表板（`features/dashboard/`，提案 3 Live monitoring）

| 區塊 | 檔案 | 內容與操作 |
|---|---|---|
| 家庭用電 | `household_card.dart` | 總用電 / 容量與百分比、負載條（綠 < 90%、橘 90–100%、紅 > 100%）、室外溫度、控制器、總開關 |
| 警告列 | `warnings_bar.dart` | 高負載、負載管理中、超載（依嚴重度上色）；沒有警告時顯示「目前沒有警告」 |
| 歷史圖表 | `history_charts.dart` | 最近 4 小時（240 模擬分鐘）的總用電與容量、各房間室溫；資料在瀏覽器端累積，載入情境或重置時清空 |
| 房間卡片 | `room_card.dart`、`hold_dialog.dart` | 室溫、目標、偏熱 / 偏冷多少、有沒有人、住戶、耗電、冷暖氣狀態；設定 / 取消**優先保留** |
| 裝置列表 | `device_list.dart`、`device_tile.dart` | 依房間分組；狀態標籤、耗電；開關或調檔位，被拒絕 / 排隊時跳出提示 |
| 延後佇列 | `queue_panel.dart` | 排隊順序、所需功率、請求時間與已等待時間；移到最前面、立即執行、取消 |
| 排程 | `schedule_panel.dart` | 新增（裝置、時間、檔位）/ 刪除排程啟動 |
| 通知 | `notifications_panel.dart` | 最近的通知與原因 |
| 決策紀錄 | `log_panel.dart` | 最近 50 筆自動決策，狀態一變就重新讀取 |

### 4.2 設定頁（`features/config/`，提案 3 Household configuration）

四個分頁，所有修改都會存進後端資料庫；輸入不合理時在對話框裡直接顯示錯誤，不會送出。

| 分頁 | 檔案 | 內容 |
|---|---|---|
| 房間 | `rooms_tab.dart`、`room_dialog.dart` | 名稱、目標溫度（16–30 °C）、散熱係數 k（0–1）；刪除前確認（還有裝置或住戶的房間後端會拒絕） |
| 裝置 | `devices_tab.dart`、`device_dialog.dart` | 名稱、房間、類型、類別；依類別顯示需要的欄位：各檔位功率、優先權 1–5、可否中斷、運轉分鐘數、冷氣 / 暖氣與每檔降溫速率 |
| 住戶 | `residents_tab.dart`、`resident_dialog.dart`、`routine_dialog.dart` | 新增 / 改名 / 刪除住戶；編輯每日作息（時間 + 房間或出門，可新增多列，自動排序、檢查重複時間） |
| 家庭 | `household_tab.dart` | 用電容量、室外溫度曲線的最低溫（凌晨 2 點）與最高溫（下午 2 點） |

### 4.3 模擬面板（`features/simulation/`，提案 6.6–6.11，給 TA 的測試介面）

| 卡片 | 檔案 | 操作 |
|---|---|---|
| 測試情境 | `scenario_card.dart` | 下拉選 8 個情境、看說明、載入；重置回種子家庭（先確認） |
| 時鐘 | `clock_card.dart` | 暫停 / 繼續、前進 1 / 10 / 60 分、速度滑桿（每秒 1–120 模擬分鐘，放開才送出） |
| 用電與控制器 | `power_card.dart` | 臨時容量（不存資料庫）、負載控制器開關、總開關跳脫時重設 |
| 室外溫度 | `outdoor_card.dart` | 釘選溫度（−30–50 °C）、恢復每日曲線 |
| 移動住戶 | `residents_card.dart` | 每位住戶一個下拉選單，選了立刻移動 |
| 故障與修復 | `faults_card.dart` | 每台裝置的狀態與「故障 / 修復」按鈕 |

## 5. 架構

### 5.1 資料流

```text
           使用者按按鈕
                │
                ▼
   ApiClient（REST，core/api/api_client.dart）──▶ 後端
                                                   │ 規則計算、狀態改變
   WsClient（WebSocket，core/api/ws_client.dart）◀─┘ 推送新的完整狀態
                │
                ▼
   appStateProvider（Riverpod，core/providers.dart）
                │
                ▼
   有用到狀態的畫面自動重畫
```

重點：按鈕**不直接修改畫面上的資料**。REST 的回傳只用來判斷成功、被拒絕或錯誤並顯示提示；畫面一律以 WebSocket 推來的狀態為準，所以多個瀏覽器分頁看到的永遠一致。

### 5.2 資料夾

```text
lib/
├── main.dart                進入點：ProviderScope 包住整個 App
├── app.dart                 路由（網址 → 畫面）、外框、主題
├── core/
│   ├── config.dart          後端位址（見第 3 節）
│   ├── providers.dart       apiClientProvider、wsClientProvider、appStateProvider、connectionStatusProvider
│   ├── history.dart         圖表用的歷史資料（最近 240 分鐘）
│   ├── format.dart          顯示格式：時間、kW、°C、百分比
│   ├── form_utils.dart      表單工具：產生 id、數字清單解析、範圍檢查
│   ├── models/              後端 JSON → Dart 類別：AppState、Clock、Household、Room、Device、Resident、
│   │                        Schedule、LoadWarning、AppNotification、LogEntry、RequestResult、Scenario 與各種 enum
│   ├── api/                 ApiClient（35 個 REST 端點）、WsClient（自動重連）、ApiException（400 / 404 / 422 / 網路錯誤）
│   └── widgets/             共用元件：外框與導覽列、連線燈與時鐘、負載條、狀態標籤、時間輸入、確認框、提示訊息、
│                            AppStateBuilder（等待中 / 錯誤 / 有資料三種畫面）
└── features/
    ├── dashboard/           監看儀表板（第 4.1 節）
    ├── config/              設定頁（第 4.2 節）
    └── simulation/          模擬面板（第 4.3 節）
test/                        測試（結構和 lib/ 對應）
└── fixtures/                由後端真實產生的 JSON 樣本，確保前後端格式一致（產生方式見 fixtures/README.md）
```

## 6. 測試

```bash
flutter test                                  # 全部（約 120 個）
flutter test test/features/simulation         # 只跑某個資料夾
```

| 資料夾 | 測什麼 |
|---|---|
| `test/models/` | 用後端樣本 JSON 解析出的資料是否正確 |
| `test/core/` | 後端位址規則、格式化、表單工具、歷史資料、ApiClient（假 HTTP）、WsClient（本機測試伺服器、斷線重連） |
| `test/features/` | 每個畫面：顯示內容、按鈕送出的請求路徑與內容、輸入檢查、確認框 |
| `test/app_test.dart` | App 啟動、導覽切換、手機寬度版面不溢出、連線燈 |

測試不需要真的後端：狀態用 `test/fixtures/state.json`，HTTP 用 `MockClient` 假裝。

## 7. 開發注意事項

- 最外層 `.gitignore` 來自 Python 範本，會忽略所有 `lib/` 資料夾，所以加了 `!frontend/lib/` 例外，否則前端程式碼不會被 git 追蹤。
- 後端回應格式改變時，請重新產生 `test/fixtures/` 的樣本，前端測試會指出哪些地方要跟著改。
- 程式註解以一行中文說明為主，並標註對應的提案章節（例如「提案 6.3」）。
