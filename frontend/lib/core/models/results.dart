/// REST 操作的回傳結果與情境清單（對應後端 RequestResultOut、RunNowOut、ScenarioOut）。
library;

import 'json_utils.dart';

/// 開關裝置 / 調檔位的結果（POST /api/devices/{id}/level）。
class RequestResult {
  const RequestResult({
    required this.deviceId,
    required this.accepted,
    required this.grantedLevel,
    required this.queued,
    required this.refused,
    this.breakerTripped = false,
  });

  final String deviceId;

  /// 是否馬上拿到電
  final bool accepted;
  final int grantedLevel;

  /// 可延後型容量不足 → 進佇列等待
  final bool queued;

  /// 即時型容量不足 → 被拒絕，畫面要提示使用者
  final bool refused;

  /// 控制器關閉時，這個請求讓用電超過容量、總開關跳脫（提案 6.10）
  final bool breakerTripped;

  factory RequestResult.fromJson(Json json) => RequestResult(
    deviceId: json['device_id'] as String,
    accepted: json['accepted'] as bool,
    grantedLevel: json['granted_level'] as int,
    queued: json['queued'] as bool,
    refused: json['refused'] as bool,
    breakerTripped: json['breaker_tripped'] as bool? ?? false,
  );
}

/// 佇列「立即執行」的結果（POST /api/queue/{id}/run-now）。
class RunNowResult {
  const RunNowResult({required this.deviceId, required this.started});

  final String deviceId;

  /// false = 容量不足，指令會保留，等有電時優先啟動
  final bool started;

  factory RunNowResult.fromJson(Json json) => RunNowResult(
    deviceId: json['device_id'] as String,
    started: json['started'] as bool,
  );
}

/// 模擬面板的一個測試情境（GET /api/sim/scenarios）。
class Scenario {
  const Scenario({
    required this.name,
    required this.title,
    required this.description,
  });

  /// 載入時用的代號，例如 "3_heatwave_washer"
  final String name;
  final String title;
  final String description;

  factory Scenario.fromJson(Json json) => Scenario(
    name: json['name'] as String,
    title: json['title'] as String,
    description: json['description'] as String,
  );
}
