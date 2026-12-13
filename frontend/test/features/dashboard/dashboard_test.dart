// 前端第 4 步：儀表板在真實狀態樣本下顯示正確的內容。

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smart_home_frontend/core/models/models.dart';
import 'package:smart_home_frontend/core/providers.dart';
import 'package:smart_home_frontend/core/widgets/load_bar.dart';
import 'package:smart_home_frontend/features/dashboard/dashboard_page.dart';
import 'package:smart_home_frontend/features/dashboard/widgets/room_card.dart';

import '../../fixture.dart';

AppState sampleState() => AppState.fromJson(loadFixture('state.json')! as Json);

/// 把 DashboardPage 放進測試環境，狀態由 [stream] 提供。
Future<void> pumpDashboard(WidgetTester tester, Stream<AppState> stream) async {
  tester.view.physicalSize = const Size(1400, 1600);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    ProviderScope(
      overrides: [appStateProvider.overrideWith((ref) => stream)],
      child: const MaterialApp(home: Scaffold(body: DashboardPage())),
    ),
  );
  await tester.pump();
}

void main() {
  testWidgets('還沒收到資料時顯示等待訊息', (tester) async {
    await pumpDashboard(tester, const Stream.empty());
    expect(find.textContaining('等待後端資料'), findsOneWidget);
    expect(find.byType(CircularProgressIndicator), findsOneWidget);
  });

  testWidgets('家庭總覽：總功率、容量與比例', (tester) async {
    await pumpDashboard(tester, Stream.value(sampleState()));
    expect(find.text('3.65 kW'), findsOneWidget);
    expect(find.text('/ 6.00 kW（61%）'), findsOneWidget);
    expect(find.text('室外 39.9 °C（每日曲線）'), findsOneWidget);
    expect(find.text('負載控制器：開'), findsOneWidget);
    expect(find.text('總開關已跳脫'), findsNothing);
  });

  testWidgets('警告列顯示種類與開始時間', (tester) async {
    await pumpDashboard(tester, Stream.value(sampleState()));
    expect(find.text('負載管理中（Day 1 13:00 起）'), findsOneWidget);
  });

  testWidgets('每個房間一張卡，顯示住戶與保留', (tester) async {
    await pumpDashboard(tester, Stream.value(sampleState()));
    expect(find.byType(RoomCard), findsNWidgets(4));

    final living = find.ancestor(
      of: find.text('Living room'),
      matching: find.byType(RoomCard),
    );
    expect(
      find.descendant(of: living, matching: find.textContaining('Alex')),
      findsOneWidget,
    );

    expect(find.text('保留中，到 Day 1 23:00'), findsOneWidget);
  });

  testWidgets('沒人的房間：冷暖氣只是優先度較低，不是不運作（提案 6.3、6.7）', (tester) async {
    // 樣本裡每個有冷氣的房間都有人或保留中，所以先把 Living room 改成沒人
    final json = loadFixture('state.json')! as Json;
    final living = (json['rooms'] as List).cast<Json>().firstWhere(
      (r) => r['id'] == 'living',
    );
    living['effectively_occupied'] = false;
    await pumpDashboard(tester, Stream.value(AppState.fromJson(json)));
    expect(find.text('沒人，冷暖氣優先度較低'), findsOneWidget);
    expect(find.textContaining('冷暖氣不運作'), findsNothing);
  });

  testWidgets('沒有警告時顯示「目前沒有警告」', (tester) async {
    final json = loadFixture('state.json')! as Json;
    json['warnings'] = [];
    await pumpDashboard(tester, Stream.value(AppState.fromJson(json)));
    expect(find.text('目前沒有警告'), findsOneWidget);
  });

  test('房間耗電是房內裝置的總和', () {
    final view = DashboardView(state: sampleState());
    final state = sampleState();
    final expected = state
        .devicesInRoom('kitchen')
        .fold(0.0, (s, d) => s + d.powerKw);
    expect(view.roomPowerKw('kitchen'), expected);
    expect(view.roomPowerKw('garage'), 0);
  });

  test('負載條顏色：< 90% 綠、90–100% 橙、> 100% 紅', () {
    expect(LoadBar.colorFor(0.5), Colors.green);
    expect(LoadBar.colorFor(0.9), Colors.orange);
    expect(LoadBar.colorFor(1.0), Colors.orange);
    expect(LoadBar.colorFor(1.01), Colors.red);
  });

  test('房間舒適度文字', () {
    expect(RoomCard.comfortText(25.3, 25), '舒適');
    expect(RoomCard.comfortText(28, 25), '偏熱 3.0°');
    expect(RoomCard.comfortText(23, 25), '偏冷 2.0°');
  });
}
