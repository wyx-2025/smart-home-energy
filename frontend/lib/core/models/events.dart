/// 排程、警告、通知與決策紀錄（對應後端 ScheduleOut、WarningOut、NotificationOut、LogEntryOut）。
library;

import 'enums.dart';
import 'json_utils.dart';

/// 尚未觸發的排程啟動（提案 3 resident actions）。
class Schedule {
  const Schedule({
    required this.id,
    required this.deviceId,
    required this.startMinute,
    required this.startText,
    required this.level,
  });

  final String id;
  final String deviceId;
  final int startMinute;
  final String startText;
  final int level;

  factory Schedule.fromJson(Json json) => Schedule(
    id: json['id'] as String,
    deviceId: json['device_id'] as String,
    startMinute: json['start_minute'] as int,
    startText: json['start_text'] as String,
    level: json['level'] as int,
  );
}

/// 持續中的警告：條件成立時出現，解除時消失（提案 6.8）。
class LoadWarning {
  const LoadWarning({required this.kind, required this.sinceMinute});

  final WarningKind kind;

  /// 從哪個模擬分鐘開始
  final int sinceMinute;

  factory LoadWarning.fromJson(Json json) => LoadWarning(
    kind: WarningKind.fromJson(json['kind']),
    sinceMinute: json['since_minute'] as int,
  );
}

/// 一則通知（提案 6.8）。取名 AppNotification 是為了避開 Flutter 內建的 Notification 類別。
class AppNotification {
  const AppNotification({
    required this.id,
    required this.minute,
    required this.timeText,
    required this.kind,
    required this.severity,
    required this.message,
    required this.targets,
  });

  /// 遞增編號，用來判斷哪些是新通知
  final int id;
  final int minute;
  final String timeText;
  final NotificationKind kind;
  final Severity severity;
  final String message;

  /// 受影響的裝置或房間 id
  final List<String> targets;

  factory AppNotification.fromJson(Json json) => AppNotification(
    id: json['id'] as int,
    minute: json['minute'] as int,
    timeText: json['time_text'] as String,
    kind: NotificationKind.fromJson(json['kind']),
    severity: Severity.fromJson(json['severity']),
    message: json['message'] as String,
    targets: List<String>.unmodifiable(json['targets'] as List),
  );
}

/// 決策紀錄的一筆：引擎每個自動動作的時間、對象、原因與數值（提案 6.9）。
class LogEntry {
  const LogEntry({
    required this.minute,
    required this.timeText,
    required this.action,
    required this.target,
    required this.cause,
    required this.values,
  });

  final int minute;
  final String timeText;

  /// 動作，例如 throttle、warning_on
  final String action;

  /// 對象：裝置、房間或警告名稱
  final String target;
  final String cause;

  /// 相關數值，例如 {"total_kw": 5.45}；值可能是數字或文字
  final Map<String, Object> values;

  factory LogEntry.fromJson(Json json) => LogEntry(
    minute: json['minute'] as int,
    timeText: json['time_text'] as String,
    action: json['action'] as String,
    target: json['target'] as String,
    cause: json['cause'] as String,
    values: Map<String, Object>.unmodifiable(json['values'] as Json),
  );
}
