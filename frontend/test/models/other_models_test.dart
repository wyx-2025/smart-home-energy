// 前端第 2 步：REST 回傳結果、決策紀錄、情境清單與 enum 的解析。

import 'package:flutter_test/flutter_test.dart';
import 'package:smart_home_frontend/core/models/models.dart';

import '../fixture.dart';

void main() {
  test('RequestResult：開熱水壺被接受', () {
    final r = RequestResult.fromJson(
      loadFixture('request_result.json')! as Json,
    );
    expect(r.deviceId, 'kettle');
    expect(r.accepted, isTrue);
    expect(r.grantedLevel, 1);
    expect(r.queued, isFalse);
    expect(r.refused, isFalse);
    expect(r.breakerTripped, isFalse);
  });

  test('RunNowResult', () {
    final r = RunNowResult.fromJson({'device_id': 'washer', 'started': false});
    expect(r.started, isFalse);
  });

  test('LogEntry：values 保留數字與文字', () {
    final log = parseList(loadFixture('log.json'), LogEntry.fromJson);
    expect(log, hasLength(5));
    final first = log.first;
    expect(first.action, 'warning_on');
    expect(first.target, 'high_load');
    expect(first.values['total_kw'], 5.45);

    final mixed = LogEntry.fromJson({
      'minute': 1,
      'time_text': 'Day 1 00:01',
      'action': 'throttle',
      'target': 'ac_living',
      'cause': 'over capacity',
      'values': {'from': 3, 'to': 1, 'reason': 'priority'},
    });
    expect(mixed.values, {'from': 3, 'to': 1, 'reason': 'priority'});
  });

  test('Scenario：8 個情境', () {
    final list = parseList(loadFixture('scenarios.json'), Scenario.fromJson);
    expect(list, hasLength(8));
    expect(list.first.name, '1_evening_return');
    expect(list.every((s) => s.title.isNotEmpty), isTrue);
  });

  group('enum', () {
    test('後端字串 ↔ enum', () {
      expect(DeviceClass.fromJson('on_demand'), DeviceClass.onDemand);
      expect(
        NotificationKind.fromJson('schedule_skipped'),
        NotificationKind.scheduleSkipped,
      );
      expect(DeviceStatus.throttled.wire, 'throttled');
      expect(DeviceStatus.throttled.label, '降檔');
    });

    test('未知的值會丟出 FormatException', () {
      expect(() => DeviceStatus.fromJson('exploded'), throwsFormatException);
    });
  });

  test('整數也能當 double 解析（JSON 的 6 和 6.0 都可以）', () {
    final h = Household.fromJson({
      'capacity_kw': 6,
      'total_power_kw': 0,
      'load_ratio': 0,
      'outdoor_temp_c': 35,
      'outdoor_mode': 'manual',
      'outdoor_min_c': 30,
      'outdoor_max_c': 40,
      'outdoor_manual_c': 35,
      'controller_enabled': true,
      'breaker_tripped': false,
    });
    expect(h.capacityKw, 6.0);
    expect(h.outdoorManualC, 35.0);
    expect(h.outdoorMode, OutdoorMode.manual);
  });
}
