/// 房間卡：室溫與目標、佔用狀態、在場住戶、保留時間（提案 6.5、6.7）。
library;

import 'package:material_ui/material_ui.dart';

import '../../../core/format.dart';
import '../../../core/models/models.dart';

class RoomCard extends StatelessWidget {
  const RoomCard({
    super.key,
    required this.room,
    required this.residentNames,
    required this.powerKw,
    this.hasClimateDevice = false,
    this.onSetHold,
    this.onCancelHold,
  });

  final Room room;

  /// 在這個房間的住戶名字
  final List<String> residentNames;

  /// 房間內所有裝置目前的耗電總和
  final double powerKw;

  /// 房間裡有沒有冷暖氣（沒有就不必提示「冷暖氣優先度較低」）
  final bool hasClimateDevice;

  /// 按「保留」時呼叫；null 就不顯示按鈕
  final VoidCallback? onSetHold;

  /// 按「取消保留」時呼叫；只有房間有保留時才顯示
  final VoidCallback? onCancelHold;

  /// 卡片寬度：一排放得下 3–4 張
  static const width = 280.0;

  /// 佔用狀態的顏色：有人綠、剛離開橙、沒人灰。
  static Color occupancyColor(OccupancyState s) => switch (s) {
    OccupancyState.occupied => Colors.green,
    OccupancyState.vacating => Colors.orange,
    OccupancyState.vacant => Colors.grey,
  };

  /// 室溫和目標差多少：在 ±0.5 °C 內算「舒適」。
  static String comfortText(double current, double target) {
    final diff = current - target;
    if (diff.abs() <= 0.5) return '舒適';
    return diff > 0
        ? '偏熱 ${diff.toStringAsFixed(1)}°'
        : '偏冷 ${(-diff).toStringAsFixed(1)}°';
  }

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final hold = room.hold;
    return SizedBox(
      width: width,
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // 標題列：房間名稱 + 佔用狀態
              Row(
                children: [
                  Expanded(
                    child: Text(room.name, style: textTheme.titleMedium),
                  ),
                  Icon(
                    Icons.circle,
                    size: 10,
                    color: occupancyColor(room.occupancy),
                  ),
                  const SizedBox(width: 4),
                  Text(room.occupancy.label),
                ],
              ),
              const SizedBox(height: 8),
              // 室溫大字，目標溫度小字
              Text(
                formatTemp(room.currentTempC),
                style: textTheme.headlineSmall,
              ),
              Text(
                '目標 ${formatTemp(room.targetTempC)} · '
                '${comfortText(room.currentTempC, room.targetTempC)}',
                style: textTheme.bodySmall,
              ),
              const Divider(height: 20),
              _Line(
                icon: Icons.person_outline,
                text: residentNames.isEmpty ? '沒有住戶' : residentNames.join('、'),
              ),
              _Line(icon: Icons.bolt, text: '耗電 ${formatKw(powerKw)}'),
              if (hold != null)
                _Line(
                  icon: Icons.lock_clock,
                  text: hold.active
                      ? '保留中，到 ${hold.endText}'
                      : '預約保留 ${formatClock(hold.startMinute ?? 0)}–${hold.endText}',
                ),
              if (hasClimateDevice && !room.effectivelyOccupied)
                const _Line(icon: Icons.ac_unit, text: '沒人，冷暖氣優先度較低'),
              if (onSetHold != null || (hold != null && onCancelHold != null))
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Wrap(
                    spacing: 8,
                    children: [
                      if (onSetHold != null)
                        TextButton.icon(
                          icon: const Icon(Icons.lock_clock, size: 18),
                          label: Text(hold == null ? '保留' : '修改保留'),
                          onPressed: onSetHold,
                        ),
                      if (hold != null && onCancelHold != null)
                        TextButton.icon(
                          icon: const Icon(Icons.lock_open, size: 18),
                          label: const Text('取消保留'),
                          onPressed: onCancelHold,
                        ),
                    ],
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

/// 卡片下半部的一行：小圖示 + 文字。
class _Line extends StatelessWidget {
  const _Line({required this.icon, required this.text});

  final IconData icon;
  final String text;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(top: 4),
      child: Row(
        children: [
          Icon(icon, size: 16),
          const SizedBox(width: 6),
          Expanded(child: Text(text)),
        ],
      ),
    );
  }
}
