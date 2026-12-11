/// 設定頁「住戶」分頁：列表、新增、修改、刪除與編輯作息。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/models/models.dart';
import '../../core/providers.dart';
import '../../core/widgets/confirm_dialog.dart';
import '../../core/widgets/feedback.dart';
import 'resident_dialog.dart';
import 'routine_dialog.dart';

class ResidentsTab extends ConsumerWidget {
  const ResidentsTab({super.key, required this.state});

  final AppState state;

  /// 房間 id → 名稱；null 表示出門
  String placeName(String? roomId) =>
      roomId == null ? '出門' : (state.roomById(roomId)?.name ?? roomId);

  /// 作息摘要，例如「07:00 Kitchen → 08:30 出門」
  String routineText(Resident r) => r.routine.isEmpty
      ? '沒有作息'
      : r.routine.map((e) => '${e.time} ${placeName(e.location)}').join(' → ');

  Future<void> _delete(BuildContext context, WidgetRef ref, Resident r) async {
    final ok = await confirmAction(
      context,
      title: '刪除 ${r.name}？',
      message: '這位住戶的作息也會一起刪除。',
    );
    if (!ok || !context.mounted) return;
    final api = ref.read(apiClientProvider);
    final result = await runApi(context, () => api.deleteResident(r.id));
    if (result != null && context.mounted) {
      showMessage(context, '已刪除 ${r.name}');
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
            icon: const Icon(Icons.person_add_alt),
            label: const Text('新增住戶'),
            onPressed: () => showDialog<void>(
              context: context,
              builder: (_) => ResidentDialog(
                rooms: state.rooms,
                existingIds: [for (final r in state.residents) r.id],
              ),
            ),
          ),
        ),
        const SizedBox(height: 8),
        for (final r in state.residents)
          Card(
            child: ListTile(
              leading: const Icon(Icons.person_outline),
              title: Text(r.name),
              subtitle: Text(
                '代號 ${r.id} · 目前在 ${placeName(r.location)}\n'
                '作息：${routineText(r)}',
              ),
              isThreeLine: true,
              onTap: () => showDialog<void>(
                context: context,
                builder: (_) => ResidentDialog(
                  resident: r,
                  rooms: state.rooms,
                  existingIds: const [],
                ),
              ),
              trailing: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  IconButton(
                    tooltip: '編輯作息',
                    icon: const Icon(Icons.schedule),
                    onPressed: () => showDialog<void>(
                      context: context,
                      builder: (_) =>
                          RoutineDialog(resident: r, rooms: state.rooms),
                    ),
                  ),
                  IconButton(
                    tooltip: '刪除',
                    icon: const Icon(Icons.delete_outline),
                    onPressed: () => _delete(context, ref, r),
                  ),
                ],
              ),
            ),
          ),
      ],
    );
  }
}
