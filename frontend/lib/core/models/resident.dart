/// 住戶與每日作息（對應後端 ResidentOut、RoutineEntryOut）。
library;

import 'json_utils.dart';

/// 作息的一筆：每天 [time] 時移動到 [location]。
class RoutineEntry {
  const RoutineEntry({required this.time, required this.location});

  /// "HH:MM"
  final String time;

  /// 房間 id；null 表示出門
  final String? location;

  factory RoutineEntry.fromJson(Json json) => RoutineEntry(
    time: json['time'] as String,
    location: json['location'] as String?,
  );

  /// 轉回 JSON，第 8 步送出作息表時用
  Json toJson() => {'time': time, 'location': location};
}

/// 一位住戶（提案 6.7）。
class Resident {
  const Resident({
    required this.id,
    required this.name,
    required this.location,
    required this.routine,
  });

  final String id;
  final String name;

  /// 目前所在房間 id；null 表示出門
  final String? location;

  /// 依時間排序的作息
  final List<RoutineEntry> routine;

  bool get isAway => location == null;

  factory Resident.fromJson(Json json) => Resident(
    id: json['id'] as String,
    name: json['name'] as String,
    location: json['location'] as String?,
    routine: parseList(json['routine'], RoutineEntry.fromJson),
  );
}
