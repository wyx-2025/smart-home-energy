/// 裝置狀態標籤：7 種狀態各有顏色（提案 6.2）。
library;

import 'package:material_ui/material_ui.dart';

import '../models/models.dart';

class DeviceStatusChip extends StatelessWidget {
  const DeviceStatusChip({super.key, required this.status});

  final DeviceStatus status;

  /// 每種狀態的顏色
  static Color colorFor(DeviceStatus status) => switch (status) {
    DeviceStatus.off => Colors.grey,
    DeviceStatus.idle => Colors.blueGrey,
    DeviceStatus.running => Colors.green,
    DeviceStatus.throttled => Colors.orange,
    DeviceStatus.suspended => Colors.deepOrange,
    DeviceStatus.deferred => Colors.blue,
    DeviceStatus.faulted => Colors.red,
  };

  @override
  Widget build(BuildContext context) {
    final color = colorFor(status);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        border: Border.all(color: color),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Text(
        status.label,
        style: TextStyle(color: color, fontWeight: FontWeight.w600),
      ),
    );
  }
}
