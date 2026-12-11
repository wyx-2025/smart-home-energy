// 前端第 7 步：設定頁的房間與裝置表單。

import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smart_home_frontend/core/api/api_client.dart';
import 'package:smart_home_frontend/core/models/models.dart';
import 'package:smart_home_frontend/core/providers.dart';
import 'package:smart_home_frontend/features/config/config_page.dart';

import '../../fixture.dart';

final requests = <http.Request>[];
http.Response Function(http.Request)? respond;

Future<void> pumpConfig(WidgetTester tester) async {
  requests.clear();
  respond = null;
  tester.view.physicalSize = const Size(1400, 1800);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);
  final api = ApiClient(
    baseUrl: 'http://backend.test',
    client: MockClient((r) async {
      requests.add(r);
      return respond?.call(r) ??
          http.Response.bytes(utf8.encode(stateFixtureText()), 200);
    }),
  );
  final state = AppState.fromJson(loadFixture('state.json')! as Json);
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        appStateProvider.overrideWith((ref) => Stream.value(state)),
        apiClientProvider.overrideWithValue(api),
      ],
      child: const MaterialApp(home: Scaffold(body: ConfigPage())),
    ),
  );
  await tester.pump();
}

Future<void> tap(WidgetTester tester, Finder f) async {
  await tester.ensureVisible(f);
  await tester.tap(f);
  await tester.pumpAndSettle();
}

Finder field(String label) => find.widgetWithText(TextFormField, label);

Object? lastBody() => jsonDecode(requests.last.body);

void main() {
  group('房間', () {
    testWidgets('列出所有房間', (tester) async {
      await pumpConfig(tester);
      expect(find.text('Living room'), findsOneWidget);
      expect(find.textContaining('代號 bedroom'), findsOneWidget);
    });

    testWidgets('新增房間：目標 35 °C 被擋，改成 24 後送出', (tester) async {
      await pumpConfig(tester);
      await tap(tester, find.text('新增房間'));
      await tester.enterText(field('名稱'), 'Guest Room');
      await tester.enterText(field('目標溫度（°C）'), '35');
      await tap(tester, find.text('儲存'));
      expect(find.text('不能大於 30'), findsOneWidget);
      expect(requests, isEmpty);

      await tester.enterText(field('目標溫度（°C）'), '24');
      await tap(tester, find.text('儲存'));
      expect(
        '${requests.last.method} ${requests.last.url.path}',
        'PUT /api/rooms/guest_room',
      );
      expect(lastBody(), {
        'name': 'Guest Room',
        'target_temp_c': 24.0,
        'heat_leak_k': 0.02,
      });
      expect(find.text('新增房間'), findsOneWidget); // 對話框關閉，回到列表
      expect(find.text('儲存'), findsNothing);
    });

    testWidgets('修改房間：沿用原本的 id 與數值', (tester) async {
      await pumpConfig(tester);
      await tap(tester, find.text('Kitchen'));
      expect(find.text('修改 Kitchen'), findsOneWidget);
      await tester.enterText(field('目標溫度（°C）'), '27');
      await tap(tester, find.text('儲存'));
      expect(requests.last.url.path, '/api/rooms/kitchen');
      expect((lastBody()! as Map)['target_temp_c'], 27.0);
    });

    testWidgets('後端錯誤顯示在對話框裡，對話框不關閉', (tester) async {
      await pumpConfig(tester);
      respond = (_) => http.Response.bytes(
        utf8.encode('{"detail":"熱散失係數 k 必須介於 0 和 1 之間"}'),
        400,
      );
      await tap(tester, find.text('Kitchen'));
      await tap(tester, find.text('儲存'));
      expect(find.text('熱散失係數 k 必須介於 0 和 1 之間'), findsOneWidget);
      expect(find.text('修改 Kitchen'), findsOneWidget);
    });

    testWidgets('刪除前先確認；取消就不送出', (tester) async {
      await pumpConfig(tester);
      await tap(tester, find.byTooltip('刪除').first);
      expect(find.text('刪除 Living room？'), findsOneWidget);
      await tap(tester, find.text('取消'));
      expect(requests, isEmpty);

      await tap(tester, find.byTooltip('刪除').first);
      await tap(tester, find.widgetWithText(FilledButton, '刪除'));
      expect(
        '${requests.last.method} ${requests.last.url.path}',
        'DELETE /api/rooms/living',
      );
    });
  });

  group('裝置', () {
    Future<void> openDevicesTab(WidgetTester tester) async {
      await pumpConfig(tester);
      await tap(tester, find.text('裝置'));
    }

    testWidgets('依房間列出裝置與規格', (tester) async {
      await openDevicesTab(tester);
      expect(find.text('Living room AC'), findsOneWidget);
      expect(
        find.text('代號 ac_living · 舒適 · 冷氣 · 0.8, 1.4, 2 kW · 優先度 4'),
        findsOneWidget,
      );
    });

    testWidgets('新增可延後裝置：只送出需要的欄位', (tester) async {
      await openDevicesTab(tester);
      await tap(tester, find.text('新增裝置'));
      await tester.enterText(field('名稱'), 'Dryer');
      await tester.enterText(field('種類'), 'dryer');
      await tester.enterText(field('各檔位功率（kW）'), '2.2');
      await tester.enterText(field('運轉時長（分鐘）'), '45');
      expect(field('各檔位升降溫速率（°C／分鐘）'), findsNothing); // 舒適型才有
      await tap(tester, find.text('儲存'));
      expect(requests.last.url.path, '/api/devices/dryer');
      expect(lastBody(), {
        'name': 'Dryer',
        'room_id': 'living',
        'device_type': 'dryer',
        'device_class': 'deferrable',
        'level_power_kw': [2.2],
        'priority': 3,
        'interruptible': true,
        'run_minutes': 45,
        'climate_mode': null,
        'level_rates_c_per_min': [],
      });
    });

    testWidgets('舒適型：速率數量要和檔位相同', (tester) async {
      await openDevicesTab(tester);
      await tap(tester, find.text('Living room AC'));
      expect(field('運轉時長（分鐘）'), findsNothing); // 舒適型沒有運轉時長
      await tester.enterText(field('各檔位升降溫速率（°C／分鐘）'), '0.1, 0.2');
      await tap(tester, find.text('儲存'));
      expect(find.text('要有 3 個（和檔位數相同）'), findsOneWidget);
      expect(requests, isEmpty);

      await tester.enterText(field('各檔位升降溫速率（°C／分鐘）'), '0.1, 0.2, 0.35');
      await tap(tester, find.text('儲存'));
      expect(requests.last.url.path, '/api/devices/ac_living');
      final body = lastBody()! as Map;
      expect(body['climate_mode'], 'cooling');
      expect(body['level_rates_c_per_min'], [0.1, 0.2, 0.35]);
      expect(body['run_minutes'], isNull);
    });

    testWidgets('檔位功率格式錯誤', (tester) async {
      await openDevicesTab(tester);
      await tap(tester, find.text('新增裝置'));
      await tester.enterText(field('名稱'), 'X');
      await tester.enterText(field('種類'), 'x');
      await tester.enterText(field('各檔位功率（kW）'), '1, abc');
      await tester.enterText(field('運轉時長（分鐘）'), '0');
      await tap(tester, find.text('儲存'));
      expect(find.text('用逗號分隔的數字，例如 0.8, 1.4, 2'), findsOneWidget);
      expect(find.text('請輸入大於 0 的整數'), findsOneWidget);
    });
  });
}
