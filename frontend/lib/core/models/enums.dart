/// 後端 enum 的 Dart 版本（對應 backend/app/engine/domain.py）。
///
/// 每個值都記下後端送來的字串 [wire]，以及畫面上要顯示的中文 [label]。
library;

/// 依後端字串找出對應的 enum 值；找不到就丟出錯誤，方便及早發現前後端不一致。
T _byWire<T extends Enum>(
  List<T> values,
  String Function(T) wireOf,
  Object? raw,
) {
  for (final value in values) {
    if (wireOf(value) == raw) return value;
  }
  throw FormatException('未知的值：$raw（應為 ${values.map(wireOf).join(' / ')}）');
}

/// 裝置的優先類別（提案 6.2）。
enum DeviceClass {
  essential('essential', '必要'),
  comfort('comfort', '舒適'),
  deferrable('deferrable', '可延後'),
  onDemand('on_demand', '即時');

  const DeviceClass(this.wire, this.label);
  final String wire;
  final String label;

  static DeviceClass fromJson(Object? raw) =>
      _byWire(values, (v) => v.wire, raw);
}

/// 冷暖氣是加熱還是冷卻（提案 6.5）。
enum ClimateMode {
  heating('heating', '暖氣'),
  cooling('cooling', '冷氣');

  const ClimateMode(this.wire, this.label);
  final String wire;
  final String label;

  static ClimateMode fromJson(Object? raw) =>
      _byWire(values, (v) => v.wire, raw);
}

/// 裝置顯示用的狀態，由後端從 desired / granted 推導（提案 6.2）。
enum DeviceStatus {
  off('off', '關閉'),
  idle('idle', '待機'),
  running('running', '運轉中'),
  throttled('throttled', '降檔'),
  suspended('suspended', '暫停'),
  deferred('deferred', '延後中'),
  faulted('faulted', '故障');

  const DeviceStatus(this.wire, this.label);
  final String wire;
  final String label;

  static DeviceStatus fromJson(Object? raw) =>
      _byWire(values, (v) => v.wire, raw);
}

/// 房間的佔用狀態（提案 6.7）。
enum OccupancyState {
  occupied('occupied', '有人'),
  vacating('vacating', '剛離開'),
  vacant('vacant', '沒人');

  const OccupancyState(this.wire, this.label);
  final String wire;
  final String label;

  static OccupancyState fromJson(Object? raw) =>
      _byWire(values, (v) => v.wire, raw);
}

/// 室外溫度的來源（提案 6.6）。
enum OutdoorMode {
  profile('profile', '每日曲線'),
  manual('manual', '手動釘選');

  const OutdoorMode(this.wire, this.label);
  final String wire;
  final String label;

  static OutdoorMode fromJson(Object? raw) =>
      _byWire(values, (v) => v.wire, raw);
}

/// 持續中的警告（提案 6.8）。
enum WarningKind {
  highLoad('high_load', '用電偏高'),
  loadManagementActive('load_management_active', '負載管理中'),
  overload('overload', '超過容量');

  const WarningKind(this.wire, this.label);
  final String wire;
  final String label;

  static WarningKind fromJson(Object? raw) =>
      _byWire(values, (v) => v.wire, raw);
}

/// 通知的種類：一次性的事件（提案 6.8）。
enum NotificationKind {
  refused('refused', '請求被拒絕'),
  interrupted('interrupted', '運轉中斷'),
  faulted('faulted', '裝置故障'),
  repaired('repaired', '裝置修復'),
  scheduleSkipped('schedule_skipped', '排程略過'),
  climateLowered('climate_lowered', '冷暖氣降檔'),
  breakerTripped('breaker_tripped', '總開關跳脫');

  const NotificationKind(this.wire, this.label);
  final String wire;
  final String label;

  static NotificationKind fromJson(Object? raw) =>
      _byWire(values, (v) => v.wire, raw);
}

/// 通知的嚴重程度，畫面用來決定顏色。
enum Severity {
  info('info', '資訊'),
  warning('warning', '警告'),
  critical('critical', '嚴重');

  const Severity(this.wire, this.label);
  final String wire;
  final String label;

  static Severity fromJson(Object? raw) => _byWire(values, (v) => v.wire, raw);
}
