/// 整個系統的即時狀態（對應後端 StateOut，提案 3 Live monitoring）。
///
/// WebSocket 每推一次，前端就整份換成新的 AppState，畫面依它重畫。
library;

import 'device.dart';
import 'events.dart';
import 'household.dart';
import 'json_utils.dart';
import 'resident.dart';
import 'room.dart';

class AppState {
  const AppState({
    required this.clock,
    required this.household,
    required this.rooms,
    required this.devices,
    required this.residents,
    required this.deferredQueue,
    required this.schedules,
    required this.warnings,
    required this.notifications,
  });

  final Clock clock;
  final Household household;
  final List<Room> rooms;
  final List<Device> devices;
  final List<Resident> residents;

  /// 延後佇列裡的裝置 id，第一個最先啟動
  final List<String> deferredQueue;
  final List<Schedule> schedules;
  final List<LoadWarning> warnings;

  /// 最近 20 則通知，舊的在前
  final List<AppNotification> notifications;

  factory AppState.fromJson(Json json) => AppState(
    clock: Clock.fromJson(json['clock'] as Json),
    household: Household.fromJson(json['household'] as Json),
    rooms: parseList(json['rooms'], Room.fromJson),
    devices: parseList(json['devices'], Device.fromJson),
    residents: parseList(json['residents'], Resident.fromJson),
    deferredQueue: List<String>.unmodifiable(json['deferred_queue'] as List),
    schedules: parseList(json['schedules'], Schedule.fromJson),
    warnings: parseList(json['warnings'], LoadWarning.fromJson),
    notifications: parseList(json['notifications'], AppNotification.fromJson),
  );

  // ---- 畫面常用的查詢 ----

  /// 依 id 找房間；找不到回傳 null（例如房間剛被刪除）
  Room? roomById(String id) => _firstOrNull(rooms, (r) => r.id == id);

  Device? deviceById(String id) => _firstOrNull(devices, (d) => d.id == id);

  Resident? residentById(String id) =>
      _firstOrNull(residents, (r) => r.id == id);

  /// 某個房間裡的所有裝置，依設定順序
  List<Device> devicesInRoom(String roomId) =>
      devices.where((d) => d.roomId == roomId).toList(growable: false);

  /// 依佇列順序排好的延後中裝置
  List<Device> get queuedDevices =>
      deferredQueue.map(deviceById).whereType<Device>().toList();
}

T? _firstOrNull<T>(List<T> items, bool Function(T) test) {
  for (final item in items) {
    if (test(item)) return item;
  }
  return null;
}
