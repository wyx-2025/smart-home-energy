/// 前端設定：後端網址。
///
/// 決定方式（由上往下，先符合的為準）：
/// 1. 執行時指定：flutter run -d chrome --dart-define=API_BASE=http://192.168.0.10:8000
/// 2. 建置版（flutter build web，由後端提供網頁）：用網頁本身的網址，前後端同一個位址
/// 3. 開發時（flutter run）：本機後端 http://127.0.0.1:8000
library;

import 'package:flutter/foundation.dart';

/// 開發時預設的後端網址
const devApiBase = 'http://127.0.0.1:8000';

/// 全域設定值（啟動時決定，執行中不會改變）。
abstract final class AppConfig {
  /// --dart-define=API_BASE=... 指定的值；沒指定時是空字串
  static const _override = String.fromEnvironment('API_BASE');

  /// 後端 REST 網址，例如 http://127.0.0.1:8000
  static final apiBase = resolveApiBase(
    override: _override,
    releaseMode: kReleaseMode,
    pageUrl: Uri.base,
  );

  /// WebSocket 網址：把 http 換成 ws（https 換成 wss），再接上 /ws
  static String get wsUrl => websocketUrlFor(apiBase);
}

/// 依上面三條規則算出後端網址。寫成獨立函式方便測試。
String resolveApiBase({
  required String override,
  required bool releaseMode,
  required Uri pageUrl,
}) {
  if (override.isNotEmpty) return override;
  if (releaseMode && pageUrl.hasAuthority) return pageUrl.origin;
  return devApiBase;
}

/// 由 REST 網址推算 WebSocket 網址。寫成獨立函式方便測試。
String websocketUrlFor(String apiBase) {
  final base = Uri.parse(apiBase);
  final scheme = base.scheme == 'https' ? 'wss' : 'ws';
  return base.replace(scheme: scheme, path: '/ws').toString();
}
