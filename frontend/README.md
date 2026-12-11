# 前端（Flutter Web）

Smart Home Energy & Comfort Automation 的瀏覽器介面。

## 需要的工具

- Flutter 3.50 以上（`flutter --version` 確認）
- Chrome

## 常用指令（都在 `frontend/` 資料夾裡執行）

```bash
flutter pub get          # 下載套件（第一次、或 pubspec.yaml 改過時）
flutter analyze          # 靜態檢查
flutter test             # 跑測試
flutter run -d chrome    # 用 Chrome 打開 App
```

## 後端位址怎麼決定（`lib/core/config.dart`）

1. 有指定 `--dart-define=API_BASE=...` 就用它，例如：
   `flutter run -d chrome --dart-define=API_BASE=http://localhost:9000`
2. 建置版（`flutter build web`，由後端提供網頁）：用網頁本身的網址，前後端同一個位址。
3. 開發時（`flutter run`）：`http://127.0.0.1:8000`。

## 建置給後端提供

```bash
flutter build web --no-web-resources-cdn
```

輸出在 `build/web/`，後端啟動時如果找到這個資料夾，就會在 http://127.0.0.1:8000 提供網頁
（位置可用環境變數 `SMARTHOME_WEB_DIR` 改）。

## 資料夾

```
lib/
  main.dart              進入點
  app.dart               路由（網址 → 畫面）與主題
  core/
    config.dart          後端位址設定
    models/              後端 JSON → Dart 類別（AppState、Room、Device…）
    api/                 REST 用戶端、WebSocket 用戶端、錯誤類別
    providers.dart       Riverpod：全 App 共用的狀態
    history.dart         最近 240 分鐘的圖表資料
    format.dart、form_utils.dart  顯示格式與表單檢查
    widgets/             共用元件（外框、狀態標籤、對話框、提示…）
  features/
    dashboard/           監看儀表板
    config/              設定：房間、裝置、住戶與作息、家庭
    simulation/          模擬面板：時鐘、室外溫度、用電、住戶、故障、情境
test/                    測試（fixtures/ 是後端產生的真實 JSON 樣本）
```
