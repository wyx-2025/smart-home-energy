/// 模擬時鐘與家庭總覽（對應後端 ClockOut、HouseholdOut）。
library;

import 'enums.dart';
import 'json_utils.dart';

/// 模擬時鐘（提案 6.1）。
class Clock {
  const Clock({
    required this.minute,
    required this.text,
    required this.paused,
    required this.speed,
  });

  /// 從模擬開始算起的第幾分鐘（Day 1 00:00 = 0）
  final int minute;

  /// 顯示用文字，例如 "Day 1 18:30"
  final String text;
  final bool paused;

  /// 每秒前進幾個模擬分鐘
  final double speed;

  factory Clock.fromJson(Json json) => Clock(
    minute: json['minute'] as int,
    text: json['text'] as String,
    paused: json['paused'] as bool,
    speed: toDouble(json['speed']),
  );
}

/// 整個家庭的電力與室外溫度（提案 6.3、6.6）。
class Household {
  const Household({
    required this.capacityKw,
    required this.totalPowerKw,
    required this.loadRatio,
    required this.outdoorTempC,
    required this.outdoorMode,
    required this.outdoorMinC,
    required this.outdoorMaxC,
    required this.outdoorManualC,
    required this.controllerEnabled,
    required this.breakerTripped,
  });

  /// 容量 C（kW）
  final double capacityKw;

  /// 目前總耗電 Σg（kW）
  final double totalPowerKw;

  /// Σg / C，負載條用（1.0 = 剛好滿載）
  final double loadRatio;
  final double outdoorTempC;
  final OutdoorMode outdoorMode;
  final double outdoorMinC;
  final double outdoorMaxC;

  /// 手動釘選的室外溫度；沒有釘選時是 null
  final double? outdoorManualC;

  /// 負載控制器是否開啟（關閉時超載會跳總開關）
  final bool controllerEnabled;
  final bool breakerTripped;

  factory Household.fromJson(Json json) => Household(
    capacityKw: toDouble(json['capacity_kw']),
    totalPowerKw: toDouble(json['total_power_kw']),
    loadRatio: toDouble(json['load_ratio']),
    outdoorTempC: toDouble(json['outdoor_temp_c']),
    outdoorMode: OutdoorMode.fromJson(json['outdoor_mode']),
    outdoorMinC: toDouble(json['outdoor_min_c']),
    outdoorMaxC: toDouble(json['outdoor_max_c']),
    outdoorManualC: toDoubleOrNull(json['outdoor_manual_c']),
    controllerEnabled: json['controller_enabled'] as bool,
    breakerTripped: json['breaker_tripped'] as bool,
  );
}
