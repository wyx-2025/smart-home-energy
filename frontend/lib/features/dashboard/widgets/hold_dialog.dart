/// 設定房間優先保留的對話框（提案 6.7 hold）。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/format.dart';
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

  /// 結束時間的檢查：不能和開始時間相同（開始留空時 = 現在的時間）。
  ///
  /// 時間會換成「接下來第一次到達」的那一刻，所以結束可以跨過午夜（例如 22:00–06:00）；
  /// 但兩個時間相同時無法判斷要保留多久，後端也會拒絕（提案 6.9 Invalid input）。
  String? _checkEnd(String end) {
    final start = normalizeHhmm(_start.text);
    final now = ref.read(appStateProvider).value?.clock.minute;
    final startText = start ?? (now == null ? null : hhmmOf(now));
    if (end == startText) return '結束時間必須晚於開始時間（不能是同一個時間）';
    return null;
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    final api = ref.read(apiClientProvider);
    // "8:00" 這種寫法也接受，送出前整理成 "08:00"
    final start = normalizeHhmm(_start.text);
    final ok = await runApi(
      context,
      () => api.setHold(
        widget.room.id,
        start: start,
        end: normalizeHhmm(_end.text)!,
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
            const Text('保留期間即使沒人，房間也當作有人，冷暖氣優先運作。'),
            TimeField(
              controller: _start,
              label: '開始時間（可留空）',
              required: false,
              helper: '留空 = 立即開始',
            ),
            TimeField(
              controller: _end,
              label: '結束時間',
              helper: '可跨過午夜，例如 22:00 到 06:00',
              extraCheck: _checkEnd,
            ),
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
