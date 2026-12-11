// 前端第 1 步：App 能啟動、導覽列可以切換三個畫面。

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smart_home_frontend/app.dart';
import 'package:smart_home_frontend/core/api/ws_client.dart';
import 'package:smart_home_frontend/core/models/models.dart';
import 'package:smart_home_frontend/core/providers.dart';
import 'package:smart_home_frontend/core/widgets/status_indicators.dart';

import 'fixture.dart';

/// 和 main() 一樣用 ProviderScope 包起來，再放進測試環境。
///
/// 測試不連真的後端：把狀態與連線狀態換成固定的假資料。
Future<void> pumpApp(
  WidgetTester tester, {
  String location = Routes.dashboard,
  ConnectionStatus status = ConnectionStatus.connected,
  Size size = const Size(1280, 800),
}) async {
  final state = AppState.fromJson(loadFixture('state.json')! as Json);
  // 測試預設視窗很小，設成筆電大小，避免版面被擠壓
  tester.view.physicalSize = size;
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        appStateProvider.overrideWith((ref) => Stream.value(state)),
        connectionStatusProvider.overrideWith((ref) => Stream.value(status)),
      ],
      child: SmartHomeApp(initialLocation: location),
    ),
  );
  await tester.pumpAndSettle();
}

/// 只在左側導覽列裡找文字（頁面標題可能和導覽文字一樣）。
Finder railItem(String label) => find.descendant(
  of: find.byType(NavigationRail),
  matching: find.text(label),
);

void main() {
  testWidgets('一開始顯示監看儀表板', (tester) async {
    await pumpApp(tester);
    expect(find.text('監看儀表板'), findsOneWidget);
    expect(find.text('Smart Home Energy & Comfort'), findsOneWidget);
  });

  testWidgets('點導覽列可以切換到設定與模擬面板', (tester) async {
    await pumpApp(tester);

    await tester.tap(railItem('設定'));
    await tester.pumpAndSettle();
    expect(find.text('新增房間'), findsOneWidget);

    await tester.tap(railItem('模擬面板'));
    await tester.pumpAndSettle();
    expect(find.text('測試情境'), findsOneWidget);

    await tester.tap(railItem('監看'));
    await tester.pumpAndSettle();
    expect(find.text('監看儀表板'), findsOneWidget);
  });

  testWidgets('直接打開網址時，導覽列亮起對應的項目', (tester) async {
    await pumpApp(tester, location: Routes.simulation);
    final rail = tester.widget<NavigationRail>(find.byType(NavigationRail));
    expect(rail.selectedIndex, 2);
  });

  testWidgets('根網址 / 會轉到儀表板', (tester) async {
    await pumpApp(tester, location: '/');
    expect(find.text('監看儀表板'), findsOneWidget);
  });

  testWidgets('標題列顯示模擬時鐘與連線燈', (tester) async {
    await pumpApp(tester);
    expect(find.text('Day 1 13:05（暫停）'), findsOneWidget);
    expect(find.text('已連線'), findsOneWidget);
  });

  testWidgets('斷線時連線燈變紅', (tester) async {
    await pumpApp(tester, status: ConnectionStatus.disconnected);
    expect(find.text('已斷線'), findsOneWidget);
    final dot = tester.widget<Icon>(
      find.descendant(
        of: find.byType(ConnectionLight),
        matching: find.byIcon(Icons.circle),
      ),
    );
    expect(dot.color, Colors.red);
  });

  testWidgets('手機寬度：導覽列移到下方，三個畫面都不會溢出', (tester) async {
    await pumpApp(tester, size: const Size(400, 800));
    expect(find.byType(NavigationRail), findsNothing);
    expect(find.byType(NavigationBar), findsOneWidget);
    expect(find.text('Smart Home Energy & Comfort'), findsNothing);

    Finder bottomItem(String label) => find.descendant(
      of: find.byType(NavigationBar),
      matching: find.text(label),
    );
    for (final label in ['設定', '模擬面板', '監看']) {
      await tester.tap(bottomItem(label));
      await tester.pumpAndSettle();
      // 版面溢出時 Flutter 會丟出例外，這裡確認沒有
      expect(tester.takeException(), isNull, reason: label);
    }
    expect(find.text('監看儀表板'), findsOneWidget);
  });
}
