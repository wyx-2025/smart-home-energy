// 前端第 5 步：裝置開關、佇列、保留與排程的按鈕會送出正確的請求，並顯示提示。

import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smart_home_frontend/core/api/api_client.dart';
import 'package:smart_home_frontend/core/models/models.dart';
import 'package:smart_home_frontend/core/providers.dart';
import 'package:smart_home_frontend/core/widgets/status_chip.dart';
import 'package:smart_home_frontend/features/dashboard/dashboard_page.dart';
import 'package:smart_home_frontend/features/dashboard/widgets/device_tile.dart';

import '../../fixture.dart';

/// 假後端：記下收到的請求，回應由 [respond] 決定（預設回傳狀態樣本）。
class FakeBackend {
  final requests = <http.Request>[];
  http.Response Function(http.Request request)? respond;

  ApiClient get client => ApiClient(
    baseUrl: 'http://backend.test',
    client: MockClient((request) async {
      requests.add(request);
      final custom = respond?.call(request);
      return custom ??
          http.Response.bytes(utf8.encode(stateFixtureText()), 200);
    }),
  );

  http.Request get last => requests.last;
  String get lastCall => '${last.method} ${last.url.path}';
  Object? get lastBody => jsonDecode(last.body);
}

http.Response jsonResponse(Object body, [int status = 200]) =>
    http.Response.bytes(utf8.encode(jsonEncode(body)), status);

late FakeBackend backend;

Future<void> pumpDashboard(WidgetTester tester) async {
  backend = FakeBackend();
  tester.view.physicalSize = const Size(1400, 4000);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);
  final state = AppState.fromJson(loadFixture('state.json')! as Json);
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        appStateProvider.overrideWith((ref) => Stream.value(state)),
        apiClientProvider.overrideWithValue(backend.client),
      ],
      child: const MaterialApp(home: Scaffold(body: DashboardPage())),
    ),
  );
  await tester.pump();
}

/// 找到某台裝置那一列
Finder tileOf(String name) =>
    find.ancestor(of: find.text(name), matching: find.byType(DeviceTile));

/// 點一個按鈕（先捲動到看得見的位置），再等畫面更新。
Future<void> tapAndSettle(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

void main() {
  group('裝置列表', () {
    testWidgets('每台裝置一列，狀態標籤與說明正確', (tester) async {
      await pumpDashboard(tester);
      expect(find.byType(DeviceTile), findsNWidgets(10));
      expect(
        find.descendant(
          of: tileOf('Study AC'),
          matching: find.byType(DeviceStatusChip),
        ),
        findsOneWidget,
      );
      expect(
        find.descendant(of: tileOf('Study AC'), matching: find.text('故障')),
        findsOneWidget,
      );
      // 必要負載沒有開關
      expect(
        find.descendant(
          of: tileOf('Refrigerator'),
          matching: find.byType(Switch),
        ),
        findsNothing,
      );
    });

    testWidgets('打開熱水壺：送出 level 1；被拒絕時顯示紅色提示', (tester) async {
      await pumpDashboard(tester);
      backend.respond = (_) => jsonResponse({
        'device_id': 'kettle',
        'accepted': false,
        'granted_level': 0,
        'queued': false,
        'refused': true,
      });
      await tapAndSettle(
        tester,
        find.descendant(
          of: tileOf('Electric kettle'),
          matching: find.byType(Switch),
        ),
      );
      expect(backend.lastCall, 'POST /api/devices/kettle/level');
      expect(backend.lastBody, {'level': 1});
      expect(find.text('Electric kettle 被拒絕：容量不足'), findsOneWidget);
    });

    testWidgets('控制器關閉時造成跳脫：顯示總開關跳脫，而不是「已加入佇列」', (tester) async {
      await pumpDashboard(tester);
      backend.respond = (_) => jsonResponse({
        'device_id': 'kettle',
        'accepted': false,
        'granted_level': 0,
        'queued': false,
        'refused': false,
        'breaker_tripped': true,
      });
      await tapAndSettle(
        tester,
        find.descendant(
          of: tileOf('Electric kettle'),
          matching: find.byType(Switch),
        ),
      );
      expect(
        find.text('Electric kettle 讓用電超過容量，總開關跳脫、全屋斷電；請到模擬面板重設'),
        findsOneWidget,
      );
    });

    testWidgets('關掉冷氣：送出 level 0', (tester) async {
      await pumpDashboard(tester);
      backend.respond = (_) => jsonResponse({
        'device_id': 'ac_living',
        'accepted': false,
        'granted_level': 0,
        'queued': false,
        'refused': false,
      });
      await tapAndSettle(
        tester,
        find.descendant(
          of: tileOf('Living room AC'),
          matching: find.byType(Switch),
        ),
      );
      expect(backend.lastBody, {'level': 0});
    });

    testWidgets('後端回 400 時顯示它的中文訊息', (tester) async {
      await pumpDashboard(tester);
      backend.respond = (_) => jsonResponse({'detail': '烤箱故障中，不接受請求'}, 400);
      await tapAndSettle(
        tester,
        find.descendant(of: tileOf('Oven'), matching: find.byType(Switch)),
      );
      expect(find.text('烤箱故障中，不接受請求'), findsOneWidget);
    });
  });

  group('延後佇列', () {
    testWidgets('依順序列出，第 1 位不能再往前移', (tester) async {
      await pumpDashboard(tester);
      final front = find.byTooltip('移到最前');
      expect(front, findsNWidgets(2));
      expect(
        tester
            .widget<IconButton>(
              find.ancestor(
                of: find.byIcon(Icons.vertical_align_top).first,
                matching: find.byType(IconButton),
              ),
            )
            .onPressed,
        isNull,
      );

      await tapAndSettle(tester, front.last);
      expect(backend.lastCall, 'POST /api/queue/washer/front');
    });

    testWidgets('顯示請求時間與已等待時間（提案 6.4）', (tester) async {
      await pumpDashboard(tester);
      // 樣本中 EV charger 與洗衣機都在 13:00 加入，現在 13:05
      expect(find.textContaining('Day 1 13:00 加入 · 已等 5 分鐘'), findsNWidgets(2));
    });

    testWidgets('立即執行容量不足時提示會優先啟動', (tester) async {
      await pumpDashboard(tester);
      backend.respond = (_) =>
          jsonResponse({'device_id': 'ev_charger', 'started': false});
      await tapAndSettle(tester, find.byTooltip('立即執行').first);
      expect(backend.lastCall, 'POST /api/queue/ev_charger/run-now');
      expect(find.text('EV charger 容量不足，有電時會優先啟動'), findsOneWidget);
    });

    testWidgets('取消排隊', (tester) async {
      await pumpDashboard(tester);
      await tapAndSettle(tester, find.byTooltip('取消排隊').last);
      expect(backend.lastCall, 'DELETE /api/queue/washer');
    });
  });

  group('房間保留', () {
    testWidgets('設定保留：時間格式錯誤時不送出，正確時送出', (tester) async {
      await pumpDashboard(tester);
      await tapAndSettle(tester, find.widgetWithText(TextButton, '保留').first);
      expect(find.text('保留 Living room'), findsOneWidget);

      await tester.enterText(
        find.widgetWithText(TextFormField, '結束時間'),
        '25:00',
      );
      await tapAndSettle(tester, find.widgetWithText(FilledButton, '設定'));
      expect(find.text('格式是 HH:MM，例如 18:30'), findsOneWidget);
      expect(backend.requests, isEmpty);

      await tester.enterText(
        find.widgetWithText(TextFormField, '結束時間'),
        '23:00',
      );
      await tapAndSettle(tester, find.widgetWithText(FilledButton, '設定'));
      expect(backend.lastCall, 'PUT /api/rooms/living/hold');
      expect(backend.lastBody, {'start': null, 'end': '23:00'});
      expect(find.text('保留 Living room'), findsNothing); // 對話框已關閉
    });

    testWidgets('結束時間和開始時間相同時擋下，不送出（提案 6.9）', (tester) async {
      await pumpDashboard(tester);
      final start = find.widgetWithText(TextFormField, '開始時間（可留空）');
      final end = find.widgetWithText(TextFormField, '結束時間');
      const error = '結束時間必須晚於開始時間（不能是同一個時間）';

      await tapAndSettle(tester, find.widgetWithText(TextButton, '保留').first);
      await tester.enterText(start, '22:00');
      await tester.enterText(end, '22:00');
      await tapAndSettle(tester, find.widgetWithText(FilledButton, '設定'));
      expect(find.text(error), findsOneWidget);

      // 開始留空 = 現在（樣本是 13:05），結束也填 13:05 一樣擋下
      await tester.enterText(start, '');
      await tester.enterText(end, '13:05');
      await tapAndSettle(tester, find.widgetWithText(FilledButton, '設定'));
      expect(find.text(error), findsOneWidget);
      expect(backend.requests, isEmpty);

      // 跨過午夜是允許的
      await tester.enterText(start, '22:00');
      await tester.enterText(end, '6:00');
      await tapAndSettle(tester, find.widgetWithText(FilledButton, '設定'));
      expect(backend.lastBody, {'start': '22:00', 'end': '06:00'});
    });

    testWidgets('有保留的房間可以取消', (tester) async {
      await pumpDashboard(tester);
      await tapAndSettle(tester, find.widgetWithText(TextButton, '取消保留'));
      expect(backend.lastCall, 'DELETE /api/rooms/bedroom/hold');
    });
  });

  group('排程', () {
    testWidgets('列出排程並可刪除', (tester) async {
      await pumpDashboard(tester);
      expect(find.text('Day 1 22:30 啟動 · 第 1 檔'), findsOneWidget);
      await tapAndSettle(tester, find.byTooltip('刪除排程'));
      expect(backend.lastCall, 'DELETE /api/schedules/sch1');
    });

    testWidgets('新增排程：選裝置、填時間', (tester) async {
      await pumpDashboard(tester);
      await tapAndSettle(tester, find.text('新增排程'));
      await tapAndSettle(tester, find.byType(DropdownButtonFormField<String>));
      await tapAndSettle(tester, find.text('Washing machine').last);
      await tester.enterText(
        find.widgetWithText(TextFormField, '啟動時間'),
        '07:30',
      );
      await tapAndSettle(tester, find.widgetWithText(FilledButton, '新增'));
      expect(backend.lastCall, 'POST /api/schedules');
      expect(backend.lastBody, {
        'device_id': 'washer',
        'at': '07:30',
        'level': 1,
      });
    });
  });

  test('說明文字與開關狀態', () {
    final state = AppState.fromJson(loadFixture('state.json')! as Json);
    final ac = state.deviceById('ac_living')!;
    expect(DeviceTile.detailText(ac), '舒適 · 冷氣 · 想要 3 檔／批准 3 檔 · 2.00 kW');
    expect(DeviceTile.isOn(ac), isTrue);
    final washer = state.deviceById('washer')!;
    expect(DeviceTile.detailText(washer), contains('佇列第 2 位'));
    expect(DeviceTile.isOn(state.deviceById('kettle')!), isFalse);
    expect(DeviceStatusChip.colorFor(DeviceStatus.throttled), Colors.orange);
  });
}
