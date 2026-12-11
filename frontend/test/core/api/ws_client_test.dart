// 前端第 3 步：WsClient 用真的本機 WebSocket 伺服器測試收狀態與自動重連。

import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:smart_home_frontend/core/api/ws_client.dart';
import 'package:smart_home_frontend/core/models/models.dart';

import '../../fixture.dart';

/// 一個假的後端：每個連進來的用戶端都會先收到一份狀態。
class FakeBackend {
  late HttpServer server;
  final sockets = <WebSocket>[];
  int connections = 0;

  Uri get uri => Uri.parse('ws://127.0.0.1:${server.port}/ws');

  Future<void> start() async {
    server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
    server.listen((request) async {
      final socket = await WebSocketTransformer.upgrade(request);
      connections++;
      sockets.add(socket);
      socket.add(stateFixtureText());
    });
  }

  /// 模擬後端關閉所有連線（例如重開伺服器）
  Future<void> dropAll() async {
    for (final s in sockets) {
      await s.close();
    }
    sockets.clear();
  }

  Future<void> stop() => server.close(force: true);
}

void main() {
  late FakeBackend backend;
  late WsClient ws;

  setUp(() async {
    backend = FakeBackend();
    await backend.start();
    ws = WsClient(backend.uri, retryDelay: const Duration(milliseconds: 50));
  });

  tearDown(() async {
    await ws.dispose();
    await backend.stop();
  });

  test('連上後收到狀態，連線狀態變成已連線', () async {
    final statuses = <ConnectionStatus>[];
    ws.statuses.listen(statuses.add);
    ws.start();

    final state = await ws.states.first.timeout(const Duration(seconds: 5));
    expect(state.clock.text, 'Day 1 13:05');
    expect(ws.latest, same(state));
    expect(ws.status, ConnectionStatus.connected);
    expect(statuses.first, ConnectionStatus.connecting);
    expect(statuses, contains(ConnectionStatus.connected));
  });

  test('新的訂閱者會先拿到最近一次的狀態', () async {
    ws.start();
    await ws.states.first.timeout(const Duration(seconds: 5));
    // 後端沒再推送，但新訂閱者馬上就拿得到
    final again = await ws.states.first.timeout(const Duration(seconds: 1));
    expect(again.household.capacityKw, 6.0);
  });

  test('後端斷線後會標成已斷線，並自動重連', () async {
    final statuses = <ConnectionStatus>[];
    ws.statuses.listen(statuses.add);
    ws.start();
    await ws.states.first.timeout(const Duration(seconds: 5));

    await backend.dropAll();
    await _waitFor(() => backend.connections == 2);
    await _waitFor(() => ws.status == ConnectionStatus.connected);
    expect(statuses, contains(ConnectionStatus.disconnected));
  });

  test('連不上時持續重試，後端起來後就連上', () async {
    final port = backend.server.port;
    await backend.stop();
    ws.start();
    await _waitFor(() => ws.status == ConnectionStatus.disconnected);

    // 在同一個 port 重新啟動後端
    backend.server = await HttpServer.bind(InternetAddress.loopbackIPv4, port);
    backend.server.listen((request) async {
      final socket = await WebSocketTransformer.upgrade(request);
      socket.add(stateFixtureText());
    });
    final state = await ws.states.first.timeout(const Duration(seconds: 5));
    expect(state.rooms, isNotEmpty);
  });

  test('收到格式錯誤的訊息不會當掉', () async {
    await backend.stop();
    backend.server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
    backend.server.listen((request) async {
      final socket = await WebSocketTransformer.upgrade(request);
      socket.add('{"not": "a state"}');
      socket.add(stateFixtureText());
    });
    ws = WsClient(backend.uri);
    ws.start();
    final errors = <Object>[];
    final state = await ws.states
        .handleError(errors.add)
        .first
        .timeout(const Duration(seconds: 5));
    expect(errors.single, isA<FormatException>());
    expect(state, isA<AppState>());
  });
}

/// 每 10ms 檢查一次條件，最多等 5 秒。
Future<void> _waitFor(bool Function() condition) async {
  final deadline = DateTime.now().add(const Duration(seconds: 5));
  while (!condition()) {
    if (DateTime.now().isAfter(deadline)) fail('等待逾時');
    await Future<void>.delayed(const Duration(milliseconds: 10));
  }
}
