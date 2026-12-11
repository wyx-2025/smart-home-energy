/// 排程啟動：列出尚未觸發的排程、新增與刪除（提案 3 resident actions）。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/models/models.dart';
import '../../../core/providers.dart';
import '../../../core/widgets/feedback.dart';
import '../../../core/widgets/time_field.dart';

class SchedulePanel extends ConsumerWidget {
  const SchedulePanel({super.key, required this.state});

  final AppState state;

  /// 可以排程的裝置：定時型（可延後、即時）且沒有故障
  static List<Device> schedulable(AppState state) => [
    for (final d in state.devices)
      if (!d.isComfort && d.deviceClass != DeviceClass.essential && !d.faulted)
        d,
  ];

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final api = ref.read(apiClientProvider);
    return Card(
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 8),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            ListTile(
              title: const Text('排程'),
              subtitle: const Text('到時間會自動送出啟動請求'),
              trailing: FilledButton.tonalIcon(
                icon: const Icon(Icons.add),
                label: const Text('新增排程'),
                onPressed: () => showDialog<void>(
                  context: context,
                  builder: (_) =>
                      AddScheduleDialog(devices: schedulable(state)),
                ),
              ),
            ),
            if (state.schedules.isEmpty)
              const ListTile(dense: true, title: Text('目前沒有排程')),
            for (final s in state.schedules)
              ListTile(
                leading: const Icon(Icons.event),
                title: Text(state.deviceById(s.deviceId)?.name ?? s.deviceId),
                subtitle: Text('${s.startText} 啟動 · 第 ${s.level} 檔'),
                trailing: IconButton(
                  tooltip: '刪除排程',
                  icon: const Icon(Icons.delete_outline),
                  onPressed: () =>
                      runApi(context, () => api.deleteSchedule(s.id)),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

/// 新增排程的對話框：選裝置、輸入時間、（多檔位時）選檔位。
class AddScheduleDialog extends ConsumerStatefulWidget {
  const AddScheduleDialog({super.key, required this.devices});

  final List<Device> devices;

  @override
  ConsumerState<AddScheduleDialog> createState() => _AddScheduleDialogState();
}

class _AddScheduleDialogState extends ConsumerState<AddScheduleDialog> {
  final _formKey = GlobalKey<FormState>();
  final _time = TextEditingController();
  String? _deviceId;
  int _level = 1;

  Device? get _device =>
      widget.devices.where((d) => d.id == _deviceId).firstOrNull;

  @override
  void dispose() {
    _time.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    final api = ref.read(apiClientProvider);
    final ok = await runApi(
      context,
      () => api.addSchedule(
        deviceId: _deviceId!,
        at: normalizeHhmm(_time.text)!,
        level: _level,
      ),
    );
    if (ok != null && mounted) Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    final device = _device;
    return AlertDialog(
      title: const Text('新增排程'),
      content: Form(
        key: _formKey,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            DropdownButtonFormField<String>(
              initialValue: _deviceId,
              decoration: const InputDecoration(labelText: '裝置'),
              items: [
                for (final d in widget.devices)
                  DropdownMenuItem(value: d.id, child: Text(d.name)),
              ],
              onChanged: (id) => setState(() {
                _deviceId = id;
                _level = 1;
              }),
              validator: (v) => v == null ? '請選擇裝置' : null,
            ),
            TimeField(
              controller: _time,
              label: '啟動時間',
              helper: '接下來第一次到達這個時間時啟動',
            ),
            if (device != null && device.hasLevels)
              DropdownButtonFormField<int>(
                initialValue: _level,
                decoration: const InputDecoration(labelText: '檔位'),
                items: [
                  for (var l = 1; l <= device.maxLevel; l++)
                    DropdownMenuItem(value: l, child: Text('第 $l 檔')),
                ],
                onChanged: (l) => setState(() => _level = l ?? 1),
              ),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('取消'),
        ),
        FilledButton(onPressed: _submit, child: const Text('新增')),
      ],
    );
  }
}
