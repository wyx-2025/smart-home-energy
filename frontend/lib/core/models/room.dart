/// 房間與優先保留（對應後端 RoomOut、HoldOut）。
library;

import 'enums.dart';
import 'json_utils.dart';

/// 房間的優先保留 hold（提案 6.7）：保留期間即使沒人也維持舒適。
class Hold {
  const Hold({
    required this.startMinute,
    required this.endMinute,
    required this.endText,
    required this.active,
  });

  /// 開始的模擬分鐘；null 表示「立即開始」
  final int? startMinute;
  final int endMinute;

  /// 顯示用，例如 "Day 1 23:00"
  final String endText;

  /// 現在是否已生效（還沒到開始時間就是 false）
  final bool active;

  factory Hold.fromJson(Json json) => Hold(
    startMinute: json['start_minute'] as int?,
    endMinute: json['end_minute'] as int,
    endText: json['end_text'] as String,
    active: json['active'] as bool,
  );
}

/// 一個房間（提案 6.5 室溫、6.7 佔用）。
class Room {
  const Room({
    required this.id,
    required this.name,
    required this.targetTempC,
    required this.currentTempC,
    required this.heatLeakK,
    required this.occupancy,
    required this.effectivelyOccupied,
    required this.residentIds,
    required this.hold,
  });

  final String id;
  final String name;
  final double targetTempC;
  final double currentTempC;

  /// 熱散失係數 k：室溫每分鐘往室外溫度靠近的比例
  final double heatLeakK;
  final OccupancyState occupancy;

  /// 有人、寬限中或保留生效中。為 false 時冷暖氣仍會運作，
  /// 只是分配電力時排在後面（提案 6.3 步驟 8、6.7）
  final bool effectivelyOccupied;

  /// 目前在這個房間的住戶 id
  final List<String> residentIds;
  final Hold? hold;

  factory Room.fromJson(Json json) => Room(
    id: json['id'] as String,
    name: json['name'] as String,
    targetTempC: toDouble(json['target_temp_c']),
    currentTempC: toDouble(json['current_temp_c']),
    heatLeakK: toDouble(json['heat_leak_k']),
    occupancy: OccupancyState.fromJson(json['occupancy']),
    effectivelyOccupied: json['effectively_occupied'] as bool,
    residentIds: List<String>.unmodifiable(json['resident_ids'] as List),
    hold: json['hold'] == null ? null : Hold.fromJson(json['hold'] as Json),
  );
}
