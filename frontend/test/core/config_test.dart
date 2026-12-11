// 後端網址 → WebSocket 網址的換算。

import 'package:flutter_test/flutter_test.dart';
import 'package:smart_home_frontend/core/config.dart';

void main() {
  test('http 換成 ws 並接上 /ws', () {
    expect(websocketUrlFor('http://127.0.0.1:8000'), 'ws://127.0.0.1:8000/ws');
  });

  test('https 換成 wss', () {
    expect(websocketUrlFor('https://example.com'), 'wss://example.com/ws');
  });

  test('預設連到本機後端', () {
    expect(AppConfig.apiBase, 'http://127.0.0.1:8000');
    expect(AppConfig.wsUrl, 'ws://127.0.0.1:8000/ws');
  });
}
