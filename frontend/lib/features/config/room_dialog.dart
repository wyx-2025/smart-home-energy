/// 新增 / 修改房間的對話框（提案 3 Household configuration）。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api/api_error.dart';
import '../../core/form_utils.dart';
import '../../core/models/models.dart';
import '../../core/providers.dart';

/// 目標溫度範圍，和後端相同（提案 6.5）
const minTargetTemp = 16.0;
const maxTargetTemp = 30.0;

class RoomDialog extends ConsumerStatefulWidget {
  /// [room] 為 null 表示新增
  const RoomDialog({super.key, this.room, required this.existingIds});

  final Room? room;

  /// 已經存在的房間 id，用來產生不重複的新 id
  final List<String> existingIds;

  @override
  ConsumerState<RoomDialog> createState() => _RoomDialogState();
}

class _RoomDialogState extends ConsumerState<RoomDialog> {
  final _formKey = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.room?.name);
  late final _target = TextEditingController(
    text: formatNumber(widget.room?.targetTempC ?? 25),
  );
  late final _leak = TextEditingController(
    text: formatNumber(widget.room?.heatLeakK ?? 0.02),
  );

  /// 後端回傳的錯誤訊息，顯示在對話框裡
  String? _error;
  bool _saving = false;

  bool get _isNew => widget.room == null;

  @override
  void dispose() {
    _name.dispose();
    _target.dispose();
    _leak.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (!_formKey.currentState!.validate()) return;
    final id = widget.room?.id ?? makeId(_name.text, widget.existingIds);
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await ref
          .read(apiClientProvider)
          .putRoom(
            id,
            name: _name.text.trim(),
            targetTempC: double.parse(_target.text),
            heatLeakK: double.parse(_leak.text),
          );
      if (mounted) Navigator.of(context).pop();
    } on ApiException catch (e) {
      setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text(_isNew ? '新增房間' : '修改 ${widget.room!.name}'),
      content: SizedBox(
        width: 360,
        child: Form(
          key: _formKey,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextFormField(
                controller: _name,
                decoration: const InputDecoration(labelText: '名稱'),
                validator: requiredText,
              ),
              TextFormField(
                controller: _target,
                decoration: const InputDecoration(
                  labelText: '目標溫度（°C）',
                  helperText: '16–30 °C',
                ),
                validator: (v) =>
                    numberInRange(v, min: minTargetTemp, max: maxTargetTemp),
              ),
              TextFormField(
                controller: _leak,
                decoration: const InputDecoration(
                  labelText: '熱散失係數 k',
                  helperText: '每分鐘室溫往室外溫度靠近的比例，預設 0.02',
                ),
                validator: (v) => numberInRange(v, min: 0, max: 1),
              ),
              if (_error case final e?)
                Padding(
                  padding: const EdgeInsets.only(top: 12),
                  child: Text(e, style: const TextStyle(color: Colors.red)),
                ),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('取消'),
        ),
        FilledButton(
          onPressed: _saving ? null : _save,
          child: const Text('儲存'),
        ),
      ],
    );
  }
}
