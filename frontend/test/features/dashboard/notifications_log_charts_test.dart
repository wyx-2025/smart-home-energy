// 前端第 6 步：通知、決策紀錄與圖表。

import 'dart:convert';

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smart_home_frontend/core/api/api_client.dart';
import 'package:smart_home_frontend/core/history.dart';
import 'package:smart_home_frontend/core/models/models.dart';
import 'package:smart_home_frontend/core/providers.dart';
import 'package:smart_home_frontend/features/dashboard/widgets/history_charts.dart';
import 'package:smart_home_frontend/features/dashboard/widgets/log_panel.dart';
import 'package:smart_home_frontend/features/dashboard/widgets/notifications_panel.dart';

import '../../fixture.dart';

AppState sample() => AppState.fromJson(loadFixture('state.json')! as Json);

Future<void> pump(
  WidgetTester tester,
  Widget child, {
  List overrides = const [],
}) async {
  tester.view.physicalSize = const Size(1400, 2000);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    ProviderScope(
      overrides: [...overrides],
      child: MaterialApp(
        home: Scaffold(body: SingleChildScrollView(child: child)),
      ),
    ),
  );
  await tester.pump();
}

void main() {
  testWidgets('通知：顯示訊息、時間與種類，新的在上面', (tester) async {
    final n = sample().notifications.single;
    final older = AppNotification(
      id: 0,
      minute: 600,
      timeText: 'Day 1 10:00',
      kind: NotificationKind.refused,
      severity: Severity.info,
      message: 'Kettle refused',
      targets: const ['kettle'],
    );
    await pump(tester, NotificationsPanel(notifications: [older, n]));
    expect(find.text('Day 1 13:00 · 裝置故障'), findsOneWidget);
    final top = tester.getTopLeft(find.text(n.message)).dy;
    final bottom = tester.getTopLeft(find.text('Kettle refused')).dy;
    expect(top, lessThan(bottom));
  });

  testWidgets('通知為空時顯示提示', (tester) async {
    await pump(tester, const NotificationsPanel(notifications: []));
    expect(find.text('目前沒有通知'), findsOneWidget);
  });

  testWidgets('決策紀錄：展開後才向後端讀取', (tester) async {
    final requests = <http.Request>[];
    final api = ApiClient(
      baseUrl: 'http://backend.test',
      client: MockClient((r) async {
        requests.add(r);
        return http.Response.bytes(
          utf8.encode(jsonEncode(loadFixture('log.json'))),
          200,
        );
      }),
    );
    await pump(
      tester,
      const LogPanel(),
      overrides: [
        apiClientProvider.overrideWithValue(api),
        appStateProvider.overrideWith((ref) => Stream.value(sample())),
      ],
    );
    expect(requests, isEmpty);

    await tester.tap(find.text('決策紀錄'));
    await tester.pumpAndSettle();
    // 收到狀態後會再讀一次，所以可能不只一個請求，但都是讀紀錄
    expect(requests, isNotEmpty);
    expect(
      requests.map((r) => '${r.url.path}?${r.url.query}'),
      everyElement('/api/log?limit=50'),
    );
    expect(find.text('warning_on · high_load'), findsOneWidget);
    expect(find.textContaining('total_kw=5.45'), findsOneWidget);
  });

  testWidgets('圖表：資料不足時顯示累積中', (tester) async {
    await pump(tester, HistoryCharts(history: const [], rooms: sample().rooms));
    expect(find.text('圖表資料累積中'), findsOneWidget);
    expect(find.byType(LineChart), findsNothing);
  });

  testWidgets('圖表：畫出用電與室溫兩張圖，每個房間一條線', (tester) async {
    final s = sample();
    var history = addToHistory(const [], s);
    final json = loadFixture('state.json')! as Json;
    (json['clock'] as Json)['minute'] = 800;
    history = addToHistory(history, AppState.fromJson(json));

    await pump(tester, HistoryCharts(history: history, rooms: s.rooms));
    final charts = tester
        .widgetList<LineChart>(find.byType(LineChart))
        .toList();
    expect(charts, hasLength(2));
    expect(charts[0].data.lineBarsData, hasLength(2)); // 總功率 + 容量
    expect(charts[1].data.lineBarsData, hasLength(5)); // 4 個房間 + 室外
    expect(charts[0].data.lineBarsData[0].spots.last.y, 3.65);
    expect(find.text('Living room'), findsOneWidget); // 圖例
  });
}
