/// 每日作息表編輯器：每天幾點移動到哪裡（提案 6.7）。送出時整份取代。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api/api_error.dart';
import '../../core/models/models.dart';
import '../../core/providers.dart';
import '../../core/widgets/time_field.dart';
import 'location_dropdown.dart';

/// 編輯中的一列：時間用文字框，位置用下拉選單。
class _Row {
  _Row(String time, this.location) : time = TextEditingController(text: time);

  final TextEditingController time;
  String? location;
}

class RoutineDialog extends ConsumerStatefulWidget {
  const RoutineDialog({super.key, required this.resident, required this.rooms});

  final Resident resident;
  final List<Room> rooms;

  @override
  ConsumerState<RoutineDialog> createState() => _RoutineDialogState();
}

class _RoutineDialogState extends ConsumerState<RoutineDialog> {
  final _formKey = GlobalKey<FormState>();
  late final List<_Row> _rows = [
    for (final e in widget.resident.routine) _Row(e.time, e.location),
  ];
  String? _error;
  bool _saving = false;

  @override
  void dispose() {
    for (final r in _rows) {
      r.time.dispose();
    }
    super.dispose();
  }

  /// 同一個時間出現兩次時回傳錯誤訊息
  String? _duplicateCheck(String? value) {
    final t = normalizeHhmm(value);
    final same = _rows.where((r) => normalizeHhmm(r.time.text) == t).length;
    return same > 1 ? '時間重複' : null;
  }

  /// 依時間排序後送出（"07:00" 這種格式直接比字串就是時間順序）
  List<RoutineEntry> _entries() {
    final entries = [
      for (final r in _rows)
        RoutineEntry(time: normalizeHhmm(r.time.text)!, location: r.location),
    ]..sort((a, b) => a.time.compareTo(b.time));
    return entries;
  }

  Future<void> _save() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await ref
          .read(apiClientProvider)
          .putRoutine(widget.resident.id, _entries());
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
      title: Text('${widget.resident.name} 的每日作息'),
      content: SizedBox(
        width: 460,
        child: Form(
          key: _formKey,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('每天到了這個時間，住戶會移動到指定的房間（或出門）。'),
                if (_rows.isEmpty)
                  const Padding(
                    padding: EdgeInsets.symmetric(vertical: 12),
                    child: Text('還沒有作息'),
                  ),
                for (final (i, row) in _rows.indexed)
                  Row(
                    key: ObjectKey(row),
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      SizedBox(
                        width: 130,
                        child: TextFormField(
                          controller: row.time,
                          decoration: const InputDecoration(
                            labelText: '時間',
                            hintText: 'HH:MM',
                            errorMaxLines: 2,
                          ),
                          validator: (v) =>
                              validateHhmm(v) ?? _duplicateCheck(v),
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: LocationDropdown(
                          label: '移動到',
                          rooms: widget.rooms,
                          value: row.location,
                          onChanged: (v) => setState(() => row.location = v),
                        ),
                      ),
                      IconButton(
                        tooltip: '刪除這一列',
                        icon: const Icon(Icons.remove_circle_outline),
                        onPressed: () => setState(() {
                          _rows.removeAt(i).time.dispose();
                        }),
                      ),
                    ],
                  ),
                const SizedBox(height: 8),
                TextButton.icon(
                  icon: const Icon(Icons.add),
                  label: const Text('新增一列'),
                  onPressed: () => setState(() => _rows.add(_Row('', null))),
                ),
                if (_error case final e?)
                  Text(e, style: const TextStyle(color: Colors.red)),
              ],
            ),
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
