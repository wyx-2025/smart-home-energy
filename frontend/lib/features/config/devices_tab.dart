/// 設定頁「裝置」分頁：依房間列出，新增、修改、刪除。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/form_utils.dart';
import '../../core/models/models.dart';
import '../../core/providers.dart';
import '../../core/widgets/confirm_dialog.dart';
import '../../core/widgets/feedback.dart';
import 'device_dialog.dart';

class DevicesTab extends ConsumerWidget {
  const DevicesTab({super.key, required this.state});

  final AppState state;

  /// 列表上的規格摘要
  static String specText(Device d) => [
    d.deviceClass.label,
    if (d.climateMode case final m?) m.label,
    '${formatNumberList(d.levelPowerKw)} kW',
    '優先度 ${d.priority}',
    if (d.runMinutes case final m?) '運轉 $m 分鐘',
    if (d.runMinutes != null) d.interruptible ? '可中斷' : '不可中斷',
  ].join(' · ');

  void _openDialog(BuildContext context, [Device? device]) => showDialog<void>(
    context: context,
    builder: (_) => DeviceDialog(
      device: device,
      rooms: state.rooms,
      existingIds: [for (final d in state.devices) d.id],
    ),
  );

  Future<void> _delete(BuildContext context, WidgetRef ref, Device d) async {
    final ok = await confirmAction(
      context,
      title: '刪除 ${d.name}？',
      message: '裝置的排程也會一起刪除。',
    );
    if (!ok || !context.mounted) return;
    final api = ref.read(apiClientProvider);
    final result = await runApi(context, () => api.deleteDevice(d.id));
    if (result != null && context.mounted) {
      showMessage(context, '已刪除 ${d.name}');
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Align(
          alignment: Alignment.centerLeft,
          child: FilledButton.icon(
            icon: const Icon(Icons.add),
            label: const Text('新增裝置'),
            onPressed: state.rooms.isEmpty ? null : () => _openDialog(context),
          ),
        ),
        for (final room in state.rooms) ...[
          Padding(
            padding: const EdgeInsets.fromLTRB(4, 16, 4, 4),
            child: Text(
              room.name,
              style: Theme.of(context).textTheme.titleMedium,
            ),
          ),
          for (final d in state.devicesInRoom(room.id))
            Card(
              child: ListTile(
                title: Text(d.name),
                subtitle: Text('代號 ${d.id} · ${specText(d)}'),
                onTap: () => _openDialog(context, d),
                trailing: IconButton(
                  tooltip: '刪除',
                  icon: const Icon(Icons.delete_outline),
                  onPressed: () => _delete(context, ref, d),
                ),
              ),
            ),
        ],
      ],
    );
  }
}
