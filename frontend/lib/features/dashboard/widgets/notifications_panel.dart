/// 通知列表：最近 20 則，依嚴重程度上色，新的在上面（提案 6.8）。
library;

import 'package:material_ui/material_ui.dart';

import '../../../core/models/models.dart';

class NotificationsPanel extends StatelessWidget {
  const NotificationsPanel({super.key, required this.notifications});

  /// 後端給的順序是舊的在前
  final List<AppNotification> notifications;

  static Color colorFor(Severity s) => switch (s) {
    Severity.info => Colors.blue,
    Severity.warning => Colors.orange,
    Severity.critical => Colors.red,
  };

  static IconData iconFor(Severity s) => switch (s) {
    Severity.info => Icons.info_outline,
    Severity.warning => Icons.warning_amber_rounded,
    Severity.critical => Icons.error_outline,
  };

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 8),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const ListTile(title: Text('通知'), subtitle: Text('最近 20 則，新的在上面')),
            if (notifications.isEmpty)
              const ListTile(dense: true, title: Text('目前沒有通知')),
            for (final n in notifications.reversed)
              ListTile(
                leading: Icon(iconFor(n.severity), color: colorFor(n.severity)),
                title: Text(n.message),
                subtitle: Text('${n.timeText} · ${n.kind.label}'),
              ),
          ],
        ),
      ),
    );
  }
}
