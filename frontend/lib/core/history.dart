/// 圖表用的歷史資料：後端不存歷史，前端每收到一個狀態就記一筆（前端計畫「用電圖表的歷史資料」）。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'models/models.dart';
import 'providers.dart';

/// 最多保留最近幾分鐘
const historyWindowMinutes = 240;

/// 某一個模擬分鐘的快照。
class HistoryPoint {
  const HistoryPoint({
    required this.minute,
    required this.totalKw,
    required this.capacityKw,
    required this.outdoorTempC,
    required this.roomTempsC,
  });

  final int minute;
  final double totalKw;
  final double capacityKw;
  final double outdoorTempC;

  /// 房間 id → 室溫
  final Map<String, double> roomTempsC;

  factory HistoryPoint.fromState(AppState s) => HistoryPoint(
    minute: s.clock.minute,
    totalKw: s.household.totalPowerKw,
    capacityKw: s.household.capacityKw,
    outdoorTempC: s.household.outdoorTempC,
    roomTempsC: {for (final r in s.rooms) r.id: r.currentTempC},
  );
}

/// 把新狀態加進歷史，回傳新的清單（不修改原本的清單）。
///
/// - 時間倒退（載入情境、重置）→ 清空重來
/// - 同一分鐘又收到狀態（例如住戶按了按鈕）→ 取代最後一筆
/// - 只保留最近 [historyWindowMinutes] 分鐘
List<HistoryPoint> addToHistory(List<HistoryPoint> history, AppState state) {
  final point = HistoryPoint.fromState(state);
  final last = history.isEmpty ? null : history.last;
  final List<HistoryPoint> base;
  if (last == null || point.minute < last.minute) {
    base = const [];
  } else if (point.minute == last.minute) {
    base = history.sublist(0, history.length - 1);
  } else {
    base = history;
  }
  final oldest = point.minute - historyWindowMinutes;
  return [
    for (final p in base)
      if (p.minute >= oldest) p,
    point,
  ];
}

/// 一直聽著 appStateProvider，每收到新狀態就更新歷史。
class HistoryNotifier extends Notifier<List<HistoryPoint>> {
  @override
  List<HistoryPoint> build() {
    ref.listen(appStateProvider, (_, next) {
      if (next.value case final s?) state = addToHistory(state, s);
    });
    // 第一筆：建立時如果已經有狀態，就先記下來
    final current = ref.read(appStateProvider).value;
    return current == null ? const [] : addToHistory(const [], current);
  }
}

final historyProvider = NotifierProvider<HistoryNotifier, List<HistoryPoint>>(
  HistoryNotifier.new,
);
