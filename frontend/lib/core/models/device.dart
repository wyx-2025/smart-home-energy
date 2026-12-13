/// 裝置的規格與執行狀態（對應後端 DeviceOut）。
library;

import 'enums.dart';
import 'json_utils.dart';

/// 一台裝置（提案 6.2）。前半是設定的規格，後半是引擎算出的執行狀態。
class Device {
  const Device({
    required this.id,
    required this.name,
    required this.roomId,
    required this.deviceType,
    required this.deviceClass,
    required this.levelPowerKw,
    required this.priority,
    required this.interruptible,
    required this.runMinutes,
    required this.climateMode,
    required this.levelRatesCPerMin,
    required this.status,
    required this.enabled,
    required this.desiredLevel,
    required this.grantedLevel,
    required this.powerKw,
    required this.remainingMinutes,
    required this.queuePosition,
    this.queuedAtMinute,
    this.queuedAtText,
    this.waitedMinutes,
    required this.runNowOrdered,
    required this.faulted,
  });

  // ---- 規格 ----
  final String id;
  final String name;
  final String roomId;

  /// 裝置種類，例如 air_conditioner、kettle
  final String deviceType;
  final DeviceClass deviceClass;

  /// 各檔位的功率（kW），第 0 個是第 1 檔
  final List<double> levelPowerKw;

  /// 優先度 1–5，數字越大越重要
  final int priority;
  final bool interruptible;

  /// 可延後 / 即時型的固定運轉時長；其他類別是 null
  final int? runMinutes;

  /// 只有舒適型有：暖氣或冷氣
  final ClimateMode? climateMode;

  /// 舒適型各檔位每分鐘改變室溫幾度
  final List<double> levelRatesCPerMin;

  // ---- 執行狀態 ----
  final DeviceStatus status;

  /// 舒適型：恆溫器控制是否開啟
  final bool enabled;

  /// 想要的檔位 d（0 = 關）
  final int desiredLevel;

  /// 實際批准的檔位 g
  final int grantedLevel;

  /// 目前耗電（kW）
  final double powerKw;

  /// 還要運轉幾分鐘；沒在跑固定時長時是 null
  final int? remainingMinutes;

  /// 在延後佇列的第幾位（從 1 開始）；不在佇列是 null
  final int? queuePosition;

  /// 加入延後佇列的模擬分鐘（請求時間）；不在佇列是 null（提案 6.4）
  final int? queuedAtMinute;

  /// 請求時間的顯示文字，例如 "Day 1 18:00"
  final String? queuedAtText;

  /// 在佇列中已等了幾分鐘（提案 6.4 time waited）
  final int? waitedMinutes;

  /// 是否已下「立即執行」但還在等電
  final bool runNowOrdered;
  final bool faulted;

  /// 最高檔位（檔位從 1 開始算）
  int get maxLevel => levelPowerKw.length;

  /// 是否有多個檔位可選（只有一檔的裝置畫面上用開關即可）
  bool get hasLevels => levelPowerKw.length > 1;

  bool get isComfort => deviceClass == DeviceClass.comfort;

  factory Device.fromJson(Json json) => Device(
    id: json['id'] as String,
    name: json['name'] as String,
    roomId: json['room_id'] as String,
    deviceType: json['device_type'] as String,
    deviceClass: DeviceClass.fromJson(json['device_class']),
    levelPowerKw: toDoubleList(json['level_power_kw']),
    priority: json['priority'] as int,
    interruptible: json['interruptible'] as bool,
    runMinutes: json['run_minutes'] as int?,
    climateMode: json['climate_mode'] == null
        ? null
        : ClimateMode.fromJson(json['climate_mode']),
    levelRatesCPerMin: toDoubleList(json['level_rates_c_per_min']),
    status: DeviceStatus.fromJson(json['status']),
    enabled: json['enabled'] as bool,
    desiredLevel: json['desired_level'] as int,
    grantedLevel: json['granted_level'] as int,
    powerKw: toDouble(json['power_kw']),
    remainingMinutes: json['remaining_minutes'] as int?,
    queuePosition: json['queue_position'] as int?,
    queuedAtMinute: json['queued_at_minute'] as int?,
    queuedAtText: json['queued_at_text'] as String?,
    waitedMinutes: json['waited_minutes'] as int?,
    runNowOrdered: json['run_now_ordered'] as bool,
    faulted: json['faulted'] as bool,
  );
}
