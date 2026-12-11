/// 設定頁「房間」分頁：列表、新增、修改、刪除。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/format.dart';
import '../../core/form_utils.dart';
import '../../core/models/models.dart';
import '../../core/providers.dart';
import '../../core/widgets/confirm_dialog.dart';
import '../../core/widgets/feedback.dart';
import 'room_dialog.dart';

class RoomsTab extends ConsumerWidget {
  const RoomsTab({super.key, required this.state});

  final AppState state;

  void _openDialog(BuildContext context, [Room? room]) => showDialog<void>(
    context: context,
    builder: (_) => RoomDialog(
      room: room,
      existingIds: [for (final r in state.rooms) r.id],
    ),
  );

  Future<void> _delete(BuildContext context, WidgetRef ref, Room room) async {
    final ok = await confirmAction(
      context,
      title: '刪除 ${room.name}？',
      message: '房間裡不能還有裝置或住戶，否則後端會拒絕。',
    );
    if (!ok || !context.mounted) return;
    final api = ref.read(apiClientProvider);
    final result = await runApi(context, () => api.deleteRoom(room.id));
    if (result != null && context.mounted) {
      showMessage(context, '已刪除 ${room.name}');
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
            label: const Text('新增房間'),
            onPressed: () => _openDialog(context),
          ),
        ),
        const SizedBox(height: 8),
        for (final room in state.rooms)
          Card(
            child: ListTile(
              leading: const Icon(Icons.meeting_room_outlined),
              title: Text(room.name),
              subtitle: Text(
                '代號 ${room.id} · 目標 ${formatTemp(room.targetTempC)} · '
                'k = ${formatNumber(room.heatLeakK)} · '
                '${state.devicesInRoom(room.id).length} 台裝置',
              ),
              onTap: () => _openDialog(context, room),
              trailing: IconButton(
                tooltip: '刪除',
                icon: const Icon(Icons.delete_outline),
                onPressed: () => _delete(context, ref, room),
              ),
            ),
          ),
      ],
    );
  }
}
