/// 警告列：目前持續中的警告與開始時間（提案 6.8）。
library;

import 'package:material_ui/material_ui.dart';

import '../../../core/format.dart';
import '../../../core/models/models.dart';

class WarningsBar extends StatelessWidget {
  const WarningsBar({super.key, required this.warnings});

  final List<LoadWarning> warnings;

  /// 警告的顏色：超載紅色，其他橙色。
  static Color colorFor(WarningKind kind) =>
      kind == WarningKind.overload ? Colors.red : Colors.orange;

  @override
  Widget build(BuildContext context) {
    if (warnings.isEmpty) {
      return const ListTile(
        leading: Icon(Icons.check_circle_outline, color: Colors.green),
        title: Text('目前沒有警告'),
      );
    }
    return Wrap(
      spacing: 8,
      runSpacing: 8,
      children: [
        for (final w in warnings)
          Chip(
            avatar: Icon(
              Icons.warning_amber_rounded,
              color: colorFor(w.kind),
              size: 20,
            ),
            label: Text('${w.kind.label}（${formatClock(w.sinceMinute)} 起）'),
            side: BorderSide(color: colorFor(w.kind)),
          ),
      ],
    );
  }
}
