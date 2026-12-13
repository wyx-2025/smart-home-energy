// 前端第 2 步：用後端真實的 StateOut 樣本測試 fromJson。

import 'package:flutter_test/flutter_test.dart';
import 'package:smart_home_frontend/core/models/models.dart';

import '../fixture.dart';

void main() {
  late AppState state;

  setUpAll(() {
    state = AppState.fromJson(loadFixture('state.json')! as Json);
  });

  test('時鐘與家庭總覽', () {
    expect(state.clock.minute, 785);
    expect(state.clock.text, 'Day 1 13:05');
    expect(state.clock.paused, isTrue);
    expect(state.clock.speed, 1.0);

    final h = state.household;
    expect(h.capacityKw, 6.0);
    expect(h.totalPowerKw, 3.65);
    expect(h.loadRatio, closeTo(0.608, 1e-9));
    expect(h.outdoorMode, OutdoorMode.profile);
    expect(h.outdoorManualC, isNull);
    expect(h.controllerEnabled, isTrue);
    expect(h.breakerTripped, isFalse);
  });

  test('房間：佔用、住戶與 hold', () {
    expect(state.rooms.map((r) => r.id), [
      'living',
      'kitchen',
      'bedroom',
      'study',
    ]);
    final living = state.roomById('living')!;
    expect(living.occupancy, OccupancyState.occupied);
    expect(living.residentIds, contains('alex'));
    expect(living.hold, isNull);

    final hold = state.roomById('bedroom')!.hold!;
    expect(hold.startMinute, isNull); // 立即開始
    expect(hold.endText, 'Day 1 23:00');
    expect(hold.active, isTrue);
  });

  test('裝置：規格與執行狀態', () {
    final ac = state.deviceById('ac_living')!;
    expect(ac.deviceClass, DeviceClass.comfort);
    expect(ac.climateMode, ClimateMode.cooling);
    expect(ac.levelPowerKw, [0.8, 1.4, 2.0]);
    expect(ac.maxLevel, 3);
    expect(ac.hasLevels, isTrue);
    expect(ac.status, DeviceStatus.running);
    expect(ac.grantedLevel, 3);
    expect(ac.powerKw, 2.0);

    final study = state.deviceById('ac_study')!;
    expect(study.faulted, isTrue);
    expect(study.status, DeviceStatus.faulted);

    final fridge = state.deviceById('fridge')!;
    expect(fridge.deviceClass, DeviceClass.essential);
    expect(fridge.climateMode, isNull);
  });

  test('延後佇列：順序與 queuePosition 一致', () {
    expect(state.deferredQueue, ['ev_charger', 'washer']);
    expect(state.queuedDevices.map((d) => d.id), ['ev_charger', 'washer']);
    expect(state.deviceById('ev_charger')!.queuePosition, 1);
    expect(state.deviceById('washer')!.status, DeviceStatus.deferred);
    expect(state.deviceById('kettle')!.queuePosition, isNull);
  });

  test('延後佇列：請求時間與已等待時間（提案 6.4）', () {
    final washer = state.deviceById('washer')!;
    expect(washer.queuedAtMinute, 780);
    expect(washer.queuedAtText, 'Day 1 13:00');
    expect(washer.waitedMinutes, 5);
    final kettle = state.deviceById('kettle')!;
    expect(kettle.queuedAtText, isNull);
    expect(kettle.waitedMinutes, isNull);
  });

  test('住戶與作息', () {
    final alex = state.residentById('alex')!;
    expect(alex.location, 'living');
    expect(alex.isAway, isFalse);
    expect(alex.routine.first.time, '07:00');
    expect(alex.routine.any((e) => e.location == null), isTrue); // 有出門的時段
    expect(alex.routine.first.toJson(), {
      'time': '07:00',
      'location': 'kitchen',
    });
  });

  test('排程、警告與通知', () {
    expect(state.schedules.single.deviceId, 'dishwasher');
    expect(state.schedules.single.startText, 'Day 1 22:30');

    expect(state.warnings.single.kind, WarningKind.loadManagementActive);

    final n = state.notifications.single;
    expect(n.kind, NotificationKind.faulted);
    expect(n.severity, Severity.warning);
    expect(n.targets, ['ac_study']);
    expect(n.message, contains('Study AC'));
  });

  test('devicesInRoom 只回傳該房間的裝置', () {
    final kitchen = state.devicesInRoom('kitchen').map((d) => d.id);
    expect(kitchen, containsAll(['fridge', 'washer', 'kettle']));
    expect(kitchen, isNot(contains('ac_living')));
  });

  test('找不到的 id 回傳 null', () {
    expect(state.roomById('garage'), isNull);
    expect(state.deviceById('tv'), isNull);
  });
}
