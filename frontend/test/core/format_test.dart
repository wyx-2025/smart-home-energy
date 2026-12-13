// 前端第 4 步：時間與數字格式。

import 'package:flutter_test/flutter_test.dart';
import 'package:smart_home_frontend/core/format.dart';

void main() {
  test('formatClock 和後端格式一致', () {
    expect(formatClock(0), 'Day 1 00:00');
    expect(formatClock(785), 'Day 1 13:05');
    expect(formatClock(1440 + 18 * 60), 'Day 2 18:00');
  });

  test('hhmmOf 只取當天的時:分', () {
    expect(hhmmOf(0), '00:00');
    expect(hhmmOf(785), '13:05');
    expect(hhmmOf(1440 + 18 * 60 + 30), '18:30');
  });

  test('功率、溫度、百分比', () {
    expect(formatKw(3.65), '3.65 kW');
    expect(formatKw(6), '6.00 kW');
    expect(formatTemp(25.26), '25.3 °C');
    expect(formatPercent(0.608), '61%');
  });
}
