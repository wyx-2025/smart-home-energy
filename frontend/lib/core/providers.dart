/// Riverpod providers：整個 App 共用的資料來源（前端計畫「架構」一節）。
///
/// 畫面用 `ref.watch(appStateProvider)` 讀狀態，資料一變就自動重畫。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'api/api_client.dart';
import 'api/ws_client.dart';
import 'config.dart';
import 'models/models.dart';

/// REST 用戶端，整個 App 只有一個。
final apiClientProvider = Provider<ApiClient>((ref) {
  final client = ApiClient(baseUrl: AppConfig.apiBase);
  ref.onDispose(client.close);
  return client;
});

/// WebSocket 用戶端：第一次被讀取時開始連線，App 結束時關閉。
final wsClientProvider = Provider<WsClient>((ref) {
  final ws = WsClient(Uri.parse(AppConfig.wsUrl))..start();
  ref.onDispose(ws.dispose);
  return ws;
});

/// 後端推來的最新狀態。還沒收到第一筆時是 loading。
final appStateProvider = StreamProvider<AppState>(
  (ref) => ref.watch(wsClientProvider).states,
);

/// 連線狀態（連線中 / 已連線 / 已斷線）。
final connectionStatusProvider = StreamProvider<ConnectionStatus>(
  (ref) => ref.watch(wsClientProvider).statuses,
);
