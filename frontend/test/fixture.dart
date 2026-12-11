/// 讀取 test/fixtures/ 裡由後端產生的 JSON 樣本。
library;

import 'dart:convert';
import 'dart:io';

/// flutter test 的工作目錄是 frontend/，所以用相對路徑即可。
Object? loadFixture(String name) =>
    jsonDecode(File('test/fixtures/$name').readAsStringSync());

/// 後端真實狀態樣本的原始文字（WebSocket 測試直接送這段文字）。
String stateFixtureText() =>
    File('test/fixtures/state.json').readAsStringSync();
