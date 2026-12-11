// 前端第 9 步：模擬面板每個按鈕送出正確的請求。

import 'dart:convert';
import 'dart:io';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smart_home_frontend/core/api/api_client.dart';
import 'package:smart_home_frontend/core/models/models.dart';
import 'package:smart_home_frontend/core/providers.dart';
import 'package:smart_home_frontend/features/simulation/simulation_page.dart';

import '../../fixture.dart';

final requests = <http.Request>[];

/// 假後端：情境清單回傳樣本，其餘一律回傳狀態樣本
http.Response fakeBackend(http.Request r) {
  if (r.method == 'GET' && r.url.path == '/api/sim/scenarios') {
    final text = File('test/fixtures/scenarios.json').readAsStringSync();
    return http.Response.bytes(utf8.encode(text), 200);
  }
  requests.add(r);
  return http.Response.bytes(utf8.encode(stateFixtureText()), 200);
}

Future<void> pumpPanel(WidgetTester tester) async {
  requests.clear();
  tester.view.physicalSize = const Size(1400, 2400);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);
  final api = ApiClient(
    baseUrl: 'http://backend.test',
    client: MockClient((r) async => fakeBackend(r)),
  );
  final state = AppState.fromJson(loadFixture('state.json')! as Json);
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        appStateProvider.overrideWith((ref) => Stream.value(state)),
        apiClientProvider.overrideWithValue(api),
      ],
      child: const MaterialApp(home: Scaffold(body: SimulationPage())),
    ),
  );
  await tester.pumpAndSettle();
}

Future<void> tap(WidgetTester tester, Finder f) async {
  await tester.ensureVisible(f);
  await tester.tap(f);
  await tester.pumpAndSettle();
}

Finder field(String label) => find.widgetWithText(TextFormField, label);

Object? lastBody() => jsonDecode(requests.last.body);

String lastCall() => '${requests.last.method} ${requests.last.url.path}';

/// 某台裝置那一列裡的按鈕
Finder deviceButton(String deviceName, String label) => find.descendant(
  of: find.widgetWithText(ListTile, deviceName),
  matching: find.text(label),
);

void main() {
  group('時鐘', () {
    testWidgets('顯示時間與暫停狀態，按「繼續」', (tester) async {
      await pumpPanel(tester);
      expect(find.text('Day 1 13:05'), findsOneWidget);
      expect(find.text('已暫停'), findsOneWidget);
      await tap(tester, find.text('繼續'));
      expect(lastCall(), 'POST /api/sim/resume');
    });

    testWidgets('前進 10 分鐘', (tester) async {
      await pumpPanel(tester);
      await tap(tester, find.text('前進 10 分'));
      expect(lastCall(), 'POST /api/sim/step');
      expect(lastBody(), {'minutes': 10});
    });

    testWidgets('拖動速度滑桿，放開時才送出', (tester) async {
      await pumpPanel(tester);
      await tester.ensureVisible(find.byType(Slider));
      await tester.drag(find.byType(Slider), const Offset(200, 0));
      await tester.pumpAndSettle();
      expect(lastCall(), 'PUT /api/sim/speed');
      expect((lastBody()! as Map)['speed'], greaterThan(1));
    });
  });

  group('室外溫度', () {
    testWidgets('釘選溫度；超出範圍不送出', (tester) async {
      await pumpPanel(tester);
      await tester.enterText(field('釘選溫度（°C）'), '60');
      await tap(tester, find.text('釘選'));
      expect(requests, isEmpty);
      expect(find.textContaining('50'), findsWidgets);

      await tester.enterText(field('釘選溫度（°C）'), '35');
      await tap(tester, find.text('釘選'));
      expect(lastCall(), 'PUT /api/sim/outdoor');
      expect(lastBody(), {'temp_c': 35});
    });

    testWidgets('沒有釘選時「恢復每日曲線」停用', (tester) async {
      await pumpPanel(tester);
      final button = find.ancestor(
        of: find.text('恢復每日曲線'),
        matching: find.byWidgetPredicate((w) => w is ButtonStyleButton),
      );
      expect(tester.widget<ButtonStyleButton>(button).onPressed, isNull);
    });
  });

  group('用電與控制器', () {
    testWidgets('臨時容量：0 被擋下，3 送出', (tester) async {
      await pumpPanel(tester);
      await tester.enterText(field('臨時容量（kW）'), '0');
      await tap(tester, find.text('套用'));
      expect(find.text('必須大於 0'), findsOneWidget);
      expect(requests, isEmpty);

      await tester.enterText(field('臨時容量（kW）'), '3');
      await tap(tester, find.text('套用'));
      expect(lastCall(), 'PUT /api/sim/capacity');
      expect(lastBody(), {'capacity_kw': 3});
    });

    testWidgets('關閉負載控制器', (tester) async {
      await pumpPanel(tester);
      await tap(tester, find.text('負載控制器'));
      expect(lastCall(), 'PUT /api/sim/controller');
      expect(lastBody(), {'enabled': false});
    });

    testWidgets('總開關沒跳脫時不能重設', (tester) async {
      await pumpPanel(tester);
      expect(find.text('總開關正常'), findsOneWidget);
      final button = tester.widget<OutlinedButton>(
        find.widgetWithText(OutlinedButton, '重設總開關'),
      );
      expect(button.onPressed, isNull);
    });
  });

  testWidgets('移動住戶：Sam 出門', (tester) async {
    await pumpPanel(tester);
    // Sam 目前在 Study（樣本資料）
    await tap(tester, find.text('Study').first);
    await tap(tester, find.text('出門').last);
    expect(lastCall(), 'POST /api/sim/residents/sam/move');
    expect(lastBody(), {'location': null});
  });

  group('故障與修復', () {
    testWidgets('故障中的裝置顯示「修復」', (tester) async {
      await pumpPanel(tester);
      await tap(tester, deviceButton('Study AC', '修復'));
      expect(lastCall(), 'POST /api/sim/devices/ac_study/repair');
    });

    testWidgets('讓熱水壺故障', (tester) async {
      await pumpPanel(tester);
      await tap(tester, deviceButton('Electric kettle', '故障'));
      expect(lastCall(), 'POST /api/sim/devices/kettle/fault');
    });
  });

  group('測試情境', () {
    testWidgets('列出 8 個情境，選第 6 個後載入', (tester) async {
      await pumpPanel(tester);
      expect(find.text('1. Evening return'), findsOneWidget);
      // 預設選第一個，顯示它的說明
      expect(find.textContaining('18:00, both residents'), findsOneWidget);
      await tap(tester, find.text('1. Evening return'));
      await tap(tester, find.text('6. AC fault in an occupied room').last);
      expect(find.textContaining('14:00, 35 °C outside'), findsOneWidget);
      await tap(tester, find.text('載入情境'));
      expect(lastCall(), 'POST /api/sim/scenarios/6_ac_fault');
      expect(find.textContaining('時鐘已暫停'), findsOneWidget);
    });

    testWidgets('重置前先確認；取消就不送出', (tester) async {
      await pumpPanel(tester);
      await tap(tester, find.text('重置回種子家庭'));
      await tap(tester, find.text('取消'));
      expect(requests, isEmpty);

      await tap(tester, find.text('重置回種子家庭'));
      await tap(tester, find.widgetWithText(FilledButton, '重置'));
      expect(lastCall(), 'POST /api/sim/reset');
    });
  });
}
