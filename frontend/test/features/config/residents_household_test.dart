// 前端第 8 步：住戶、作息表與家庭設定。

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

Future<void> pumpTab(WidgetTester tester, String tab) async {
  requests.clear();
  tester.view.physicalSize = const Size(1400, 1800);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);
  final api = ApiClient(
    baseUrl: 'http://backend.test',
    client: MockClient((r) async {
      requests.add(r);
      return http.Response.bytes(utf8.encode(stateFixtureText()), 200);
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
  await tap(tester, find.text(tab));
}

Future<void> tap(WidgetTester tester, Finder f) async {
  await tester.ensureVisible(f);
  await tester.tap(f);
  await tester.pumpAndSettle();
}

Finder field(String label) => find.widgetWithText(TextFormField, label);

Object? lastBody() => jsonDecode(requests.last.body);

String lastCall() => '${requests.last.method} ${requests.last.url.path}';

void main() {
  group('住戶', () {
    testWidgets('列出住戶、目前位置與作息摘要', (tester) async {
      await pumpTab(tester, '住戶');
      expect(find.textContaining('目前在 Living room'), findsOneWidget);
      expect(
        find.textContaining('07:00 Kitchen → 08:30 出門 → 18:00 Living room'),
        findsOneWidget,
      );
    });

    testWidgets('新增住戶：名字與起始位置', (tester) async {
      await pumpTab(tester, '住戶');
      await tap(tester, find.text('新增住戶'));
      await tester.enterText(field('名字'), 'Jamie');
      await tap(tester, find.text('出門').last);
      await tap(tester, find.text('Study').last);
      await tap(tester, find.text('儲存'));
      expect(lastCall(), 'PUT /api/residents/jamie');
      expect(lastBody(), {'name': 'Jamie', 'location': 'study'});
    });

    testWidgets('修改住戶只改名字，不送位置', (tester) async {
      await pumpTab(tester, '住戶');
      await tap(tester, find.text('Alex'));
      expect(find.text('起始位置'), findsNothing);
      await tester.enterText(field('名字'), 'Alexa');
      await tap(tester, find.text('儲存'));
      expect(lastCall(), 'PUT /api/residents/alex');
      expect(lastBody(), {'name': 'Alexa', 'location': null});
    });

    testWidgets('刪除住戶前先確認', (tester) async {
      await pumpTab(tester, '住戶');
      await tap(tester, find.byTooltip('刪除').first);
      await tap(tester, find.widgetWithText(FilledButton, '刪除'));
      expect(lastCall(), 'DELETE /api/residents/alex');
    });
  });

  group('作息表', () {
    testWidgets('新增一列並排序後整份送出', (tester) async {
      await pumpTab(tester, '住戶');
      await tap(tester, find.byTooltip('編輯作息').first);
      expect(find.text('Alex 的每日作息'), findsOneWidget);
      expect(field('時間'), findsNWidgets(4));

      await tap(tester, find.text('新增一列'));
      await tester.enterText(field('時間').last, '12:00');
      await tap(tester, find.widgetWithText(FilledButton, '儲存'));
      expect(lastCall(), 'PUT /api/residents/alex/routine');
      final body = lastBody()! as List;
      expect(body.map((e) => e['time']), [
        '07:00',
        '08:30',
        '12:00',
        '18:00',
        '22:30',
      ]);
      expect(body[2], {'time': '12:00', 'location': null});
    });

    testWidgets('時間格式錯誤或重複時不送出', (tester) async {
      await pumpTab(tester, '住戶');
      await tap(tester, find.byTooltip('編輯作息').first);
      await tester.enterText(field('時間').first, '7:0');
      await tester.enterText(field('時間').at(1), '18:00');
      await tap(tester, find.widgetWithText(FilledButton, '儲存'));
      expect(find.text('格式是 HH:MM，例如 18:30'), findsOneWidget);
      expect(find.text('時間重複'), findsNWidgets(2));
      expect(requests, isEmpty);
    });

    testWidgets('刪除一列', (tester) async {
      await pumpTab(tester, '住戶');
      await tap(tester, find.byTooltip('編輯作息').first);
      await tap(tester, find.byTooltip('刪除這一列').first);
      await tap(tester, find.widgetWithText(FilledButton, '儲存'));
      expect((lastBody()! as List).map((e) => e['time']), [
        '08:30',
        '18:00',
        '22:30',
      ]);
    });
  });

  testWidgets('作息：8:10 這種寫法會整理成 08:10 再送出', (tester) async {
    await pumpTab(tester, '住戶');
    await tap(tester, find.byTooltip('編輯作息').first);
    await tester.enterText(field('時間').first, '6:45');
    await tap(tester, find.widgetWithText(FilledButton, '儲存'));
    expect((lastBody()! as List).first['time'], '06:45');
  });

  group('家庭', () {
    testWidgets('預先填入目前的值，儲存送出 PUT /api/household', (tester) async {
      await pumpTab(tester, '家庭');
      expect(find.widgetWithText(TextFormField, '6'), findsOneWidget);
      await tester.enterText(field('用電容量 C（kW）'), '7.5');
      await tap(tester, find.widgetWithText(FilledButton, '儲存'));
      expect(lastCall(), 'PUT /api/household');
      expect(lastBody(), {
        'capacity_kw': 7.5,
        'outdoor_min_c': 30.0,
        'outdoor_max_c': 40.0,
      });
      expect(find.text('已儲存家庭設定'), findsOneWidget);
    });

    testWidgets('容量 0、最高溫低於最低溫會被擋', (tester) async {
      await pumpTab(tester, '家庭');
      await tester.enterText(field('用電容量 C（kW）'), '0');
      await tester.enterText(field('室外最高溫（°C）'), '20');
      await tap(tester, find.widgetWithText(FilledButton, '儲存'));
      expect(find.text('必須大於 0'), findsOneWidget);
      expect(find.text('不可低於最低溫'), findsOneWidget);
      expect(requests, isEmpty);
    });
  });
}
