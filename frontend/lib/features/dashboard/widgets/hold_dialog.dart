/// 設定房間優先保留的對話框（提案 6.7 hold）。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/models/models.dart';
import '../../../core/providers.dart';
import '../../../core/widgets/feedback.dart';
import '../../../core/widgets/time_field.dart';

class HoldDialog extends ConsumerStatefulWidget {
  const HoldDialog({super.key, required this.room});

  final Room room;

  @override
  ConsumerState<HoldDialog> createState() => _HoldDialogState();
}

class _HoldDialogState extends ConsumerState<HoldDialog> {
  final _formKey = GlobalKey<FormState>();
  final _start = TextEditingController();
  final _end = TextEditingController();

  @override
  void dispose() {
    _start.dispose();
    _end.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    final api = ref.read(apiClientProvider);
    final start = _start.text.trim();
    final ok = await runApi(
      context,
      () => api.setHold(
        widget.room.id,
        start: start.isEmpty ? null : start,
        end: _end.text.trim(),
      ),
    );
    if (ok != null && mounted) Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text('保留 ${widget.room.name}'),
      content: Form(
        key: _formKey,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Text('保留期間即使沒人，冷暖氣也會維持目標溫度。'),
            TimeField(
              controller: _start,
              label: '開始時間（可留空）',
              required: false,
              helper: '留空 = 立即開始',
            ),
            TimeField(controller: _end, label: '結束時間'),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('取消'),
        ),
        FilledButton(onPressed: _submit, child: const Text('設定')),
      ],
    );
  }
}
