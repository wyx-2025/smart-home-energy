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

後端位址預設是 `http://127.0.0.1:8000`，要改的話：

```bash
flutter run -d chrome --dart-define=API_BASE=http://localhost:9000
```

## 資料夾

```
lib/
  main.dart            進入點
  app.dart             路由（網址 → 畫面）與主題
  core/config.dart     後端位址設定
  core/widgets/        共用元件（外框、導覽列、佔位卡片）
  features/            三個主要畫面：dashboard / config / simulation
test/                  測試
```
