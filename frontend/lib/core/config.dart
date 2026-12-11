/// 前端設定：後端網址。
///
/// 預設連到本機後端；需要時可以在執行時覆寫：
///   flutter run -d chrome --dart-define=API_BASE=http://192.168.0.10:8000
library;

/// 全域設定值（編譯時決定，執行中不會改變）。
abstract final class AppConfig {
  /// 後端 REST 網址，例如 http://127.0.0.1:8000
  static const apiBase = String.fromEnvironment(
    'API_BASE',
    defaultValue: 'http://127.0.0.1:8000',
  );

  /// WebSocket 網址：把 http 換成 ws（https 換成 wss），再接上 /ws
  static String get wsUrl => websocketUrlFor(apiBase);
}

/// 由 REST 網址推算 WebSocket 網址。寫成獨立函式方便測試。
String websocketUrlFor(String apiBase) {
  final base = Uri.parse(apiBase);
  final scheme = base.scheme == 'https' ? 'wss' : 'ws';
  return base.replace(scheme: scheme, path: '/ws').toString();
}
