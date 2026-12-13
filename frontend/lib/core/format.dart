/// 畫面上共用的時間與數字格式。
library;

import 'package:intl/intl.dart';

const minutesPerDay = 1440;

/// 模擬分鐘 → "Day 1 08:00"，和後端 format_clock 相同。
String formatClock(int minute) {
  final day = minute ~/ minutesPerDay + 1;
  return 'Day $day ${hhmmOf(minute)}';
}

/// 模擬分鐘 → 當天的 "HH:MM"，例如 1110 → "18:30"。
String hhmmOf(int minute) {
  final ofDay = minute % minutesPerDay;
  final hh = (ofDay ~/ 60).toString().padLeft(2, '0');
  final mm = (ofDay % 60).toString().padLeft(2, '0');
  return '$hh:$mm';
}

final _kw = NumberFormat('0.00');
final _temp = NumberFormat('0.0');

/// 功率，例如 "3.65 kW"
String formatKw(double kw) => '${_kw.format(kw)} kW';

/// 溫度，例如 "25.3 °C"
String formatTemp(double celsius) => '${_temp.format(celsius)} °C';

/// 百分比，例如 0.608 → "61%"
String formatPercent(double ratio) => '${(ratio * 100).round()}%';
