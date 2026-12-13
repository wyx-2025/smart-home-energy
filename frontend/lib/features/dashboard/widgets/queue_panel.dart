/// 延後佇列：排隊順序、需要的功率、請求時間、已等待時間與操作（提案 6.4）。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/format.dart';
import '../../../core/models/models.dart';
import '../../../core/providers.dart';
import '../../../core/widgets/feedback.dart';

class QueuePanel extends ConsumerWidget {
  const QueuePanel({super.key, required this.queued});

  /// 依佇列順序排好的裝置
  final List<Device> queued;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final api = ref.read(apiClientProvider);
    return Card(
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 8),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const ListTile(title: Text('延後佇列'), subtitle: Text('有電時由上而下依序啟動')),
            if (queued.isEmpty)
              const ListTile(dense: true, title: Text('目前沒有裝置在排隊')),
            for (final (index, d) in queued.indexed)
              ListTile(
                leading: CircleAvatar(child: Text('${index + 1}')),
                title: Text(d.name),
                subtitle: Text(
                  [
                    formatKw(d.levelPowerKw[d.desiredLevel - 1]),
                    if (d.runMinutes case final m?) '運轉 $m 分鐘',
                    if (d.queuedAtText case final at?) '$at 加入',
                    if (d.waitedMinutes case final w?) '已等 $w 分鐘',
                    if (d.runNowOrdered) '已下「立即執行」，等電中',
                  ].join(' · '),
                ),
                trailing: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    IconButton(
                      tooltip: '移到最前',
                      icon: const Icon(Icons.vertical_align_top),
                      onPressed: index == 0
                          ? null
                          : () => runApi(
                              context,
                              () => api.queueMoveToFront(d.id),
                            ),
                    ),
                    IconButton(
                      tooltip: '立即執行',
                      icon: const Icon(Icons.play_circle_outline),
                      onPressed: d.runNowOrdered
                          ? null
                          : () async {
                              final r = await runApi(
                                context,
                                () => api.queueRunNow(d.id),
                              );
                              if (r != null && !r.started && context.mounted) {
                                showMessage(context, '${d.name} 容量不足，有電時會優先啟動');
                              }
                            },
                    ),
                    IconButton(
                      tooltip: '取消排隊',
                      icon: const Icon(Icons.close),
                      onPressed: () =>
                          runApi(context, () => api.queueCancel(d.id)),
                    ),
                  ],
                ),
              ),
          ],
        ),
      ),
    );
  }
}
