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

  group('resolveApiBase', () {
    final page = Uri.parse('http://192.168.0.5:8000/#/dashboard');

    test('有指定 API_BASE 就用它', () {
      expect(
        resolveApiBase(
          override: 'http://10.0.0.2:9000',
          releaseMode: true,
          pageUrl: page,
        ),
        'http://10.0.0.2:9000',
      );
    });

    test('建置版：用網頁本身的網址（前後端同一個位址）', () {
      expect(
        resolveApiBase(override: '', releaseMode: true, pageUrl: page),
        'http://192.168.0.5:8000',
      );
    });

    test('開發時：連本機後端', () {
      expect(
        resolveApiBase(override: '', releaseMode: false, pageUrl: page),
        devApiBase,
      );
    });
  });
}
