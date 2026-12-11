/// 新增 / 修改住戶的對話框（提案 3 Household configuration、6.7）。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api/api_error.dart';
import '../../core/form_utils.dart';
import '../../core/models/models.dart';
import '../../core/providers.dart';
import 'location_dropdown.dart';

class ResidentDialog extends ConsumerStatefulWidget {
  /// [resident] 為 null 表示新增
  const ResidentDialog({
    super.key,
    this.resident,
    required this.rooms,
    required this.existingIds,
  });

  final Resident? resident;
  final List<Room> rooms;
  final List<String> existingIds;

  @override
  ConsumerState<ResidentDialog> createState() => _ResidentDialogState();
}

class _ResidentDialogState extends ConsumerState<ResidentDialog> {
  final _formKey = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.resident?.name);

  /// 起始位置（只在新增時使用；null = 出門）
  String? _location;
  String? _error;
  bool _saving = false;

  bool get _isNew => widget.resident == null;

  @override
  void dispose() {
    _name.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (!_formKey.currentState!.validate()) return;
    final id = widget.resident?.id ?? makeId(_name.text, widget.existingIds);
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await ref
          .read(apiClientProvider)
          .putResident(
            id,
            name: _name.text.trim(),
            location: _isNew ? _location : null,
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
      title: Text(_isNew ? '新增住戶' : '修改 ${widget.resident!.name}'),
      content: SizedBox(
        width: 360,
        child: Form(
          key: _formKey,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextFormField(
                controller: _name,
                decoration: const InputDecoration(labelText: '名字'),
                validator: requiredText,
              ),
              // 修改時不改位置：位置由作息或模擬面板移動
              if (_isNew)
                LocationDropdown(
                  label: '起始位置',
                  rooms: widget.rooms,
                  value: _location,
                  onChanged: (v) => setState(() => _location = v),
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
