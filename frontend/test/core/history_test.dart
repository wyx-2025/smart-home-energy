// 前端第 6 步：圖表歷史的累積規則。

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:smart_home_frontend/core/history.dart';
import 'package:smart_home_frontend/core/models/models.dart';
import 'package:smart_home_frontend/core/providers.dart';

import '../fixture.dart';

/// 樣本狀態，但把時間與總功率改掉
AppState stateAt(int minute, {double kw = 1.0}) {
  final json = loadFixture('state.json')! as Json;
  (json['clock'] as Json)['minute'] = minute;
  (json['household'] as Json)['total_power_kw'] = kw;
  return AppState.fromJson(json);
}

void main() {
  test('依時間累積，並記下各房間室溫', () {
    var h = addToHistory(const [], stateAt(10));
    h = addToHistory(h, stateAt(11));
    expect(h.map((p) => p.minute), [10, 11]);
    expect(h.last.roomTempsC.keys, containsAll(['living', 'study']));
    expect(h.last.capacityKw, 6.0);
  });

  test('同一分鐘再收到狀態：取代最後一筆', () {
    var h = addToHistory(const [], stateAt(10, kw: 1));
    h = addToHistory(h, stateAt(10, kw: 3));
    expect(h, hasLength(1));
    expect(h.single.totalKw, 3);
  });

  test('時間倒退（載入情境 / 重置）：清空重來', () {
    var h = addToHistory(const [], stateAt(600));
    h = addToHistory(h, stateAt(601));
    h = addToHistory(h, stateAt(0));
    expect(h.map((p) => p.minute), [0]);
  });

  test('只保留最近 240 分鐘', () {
    var h = <HistoryPoint>[];
    for (var m = 0; m <= 300; m += 10) {
      h = addToHistory(h, stateAt(m));
    }
    expect(h.first.minute, 60);
    expect(h.last.minute, 300);
  });

  test('historyProvider 會跟著 appStateProvider 更新', () async {
    final container = ProviderContainer(
      overrides: [
        appStateProvider.overrideWith(
          (ref) => Stream.fromIterable([stateAt(1), stateAt(2), stateAt(3)]),
        ),
      ],
    );
    addTearDown(container.dispose);
    container.listen(historyProvider, (_, _) {});
    await Future<void>.delayed(Duration.zero);
    await Future<void>.delayed(Duration.zero);
    expect(container.read(historyProvider).map((p) => p.minute), [1, 2, 3]);
  });
}
