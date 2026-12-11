/// 新增 / 修改裝置的對話框：依裝置類別顯示需要的欄位（提案 3 Household configuration、6.2）。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api/api_error.dart';
import '../../core/form_utils.dart';
import '../../core/models/models.dart';
import '../../core/providers.dart';

class DeviceDialog extends ConsumerStatefulWidget {
  /// [device] 為 null 表示新增
  const DeviceDialog({
    super.key,
    this.device,
    required this.rooms,
    required this.existingIds,
  });

  final Device? device;
  final List<Room> rooms;
  final List<String> existingIds;

  @override
  ConsumerState<DeviceDialog> createState() => _DeviceDialogState();
}

class _DeviceDialogState extends ConsumerState<DeviceDialog> {
  final _formKey = GlobalKey<FormState>();
  late final Device? _d = widget.device;

  late final _name = TextEditingController(text: _d?.name);
  late final _type = TextEditingController(text: _d?.deviceType);
  late final _levels = TextEditingController(
    text: _d == null ? '' : formatNumberList(_d.levelPowerKw),
  );
  late final _runMinutes = TextEditingController(
    text: _d?.runMinutes?.toString() ?? '',
  );
  late final _rates = TextEditingController(
    text: _d == null ? '' : formatNumberList(_d.levelRatesCPerMin),
  );

  late String? _roomId = _d?.roomId ?? widget.rooms.firstOrNull?.id;
  late DeviceClass _class = _d?.deviceClass ?? DeviceClass.deferrable;
  late int _priority = _d?.priority ?? 3;
  late bool _interruptible = _d?.interruptible ?? true;
  late ClimateMode _climate = _d?.climateMode ?? ClimateMode.cooling;

  String? _error;
  bool _saving = false;

  /// 可延後與即時型有固定運轉時長、可以設定能否中斷
  bool get _isTimed =>
      _class == DeviceClass.deferrable || _class == DeviceClass.onDemand;

  bool get _isComfort => _class == DeviceClass.comfort;

  @override
  void dispose() {
    for (final c in [_name, _type, _levels, _runMinutes, _rates]) {
      c.dispose();
    }
    super.dispose();
  }

  /// 各檔功率：至少一個、每個都大於 0
  String? _validateLevels(String? text) {
    final values = parseNumberList(text ?? '');
    if (values == null) return '用逗號分隔的數字，例如 0.8, 1.4, 2';
    if (values.any((v) => v <= 0)) return '每個檔位的功率都要大於 0';
    return null;
  }

  /// 升降溫速率：數量要和檔位一樣
  String? _validateRates(String? text) {
    final rates = parseNumberList(text ?? '');
    if (rates == null) return '用逗號分隔的數字，例如 0.1, 0.2, 0.3';
    final levels = parseNumberList(_levels.text);
    if (levels != null && rates.length != levels.length) {
      return '要有 ${levels.length} 個（和檔位數相同）';
    }
    return null;
  }

  String? _validateRunMinutes(String? text) {
    final v = int.tryParse(text?.trim() ?? '');
    return (v == null || v <= 0) ? '請輸入大於 0 的整數' : null;
  }

  Future<void> _save() async {
    if (!_formKey.currentState!.validate()) return;
    final id = _d?.id ?? makeId(_name.text, widget.existingIds);
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await ref
          .read(apiClientProvider)
          .putDevice(
            id,
            name: _name.text.trim(),
            roomId: _roomId!,
            deviceType: _type.text.trim(),
            deviceClass: _class,
            levelPowerKw: parseNumberList(_levels.text)!,
            priority: _priority,
            // 只送這個類別用得到的欄位，其他用預設值
            interruptible: _isTimed ? _interruptible : true,
            runMinutes: _isTimed ? int.parse(_runMinutes.text.trim()) : null,
            climateMode: _isComfort ? _climate : null,
            levelRatesCPerMin: _isComfort ? parseNumberList(_rates.text)! : [],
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
      title: Text(_d == null ? '新增裝置' : '修改 ${_d.name}'),
      content: SizedBox(
        width: 420,
        child: Form(
          key: _formKey,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                TextFormField(
                  controller: _name,
                  decoration: const InputDecoration(labelText: '名稱'),
                  validator: requiredText,
                ),
                DropdownButtonFormField<String>(
                  initialValue: _roomId,
                  decoration: const InputDecoration(labelText: '房間'),
                  items: [
                    for (final r in widget.rooms)
                      DropdownMenuItem(value: r.id, child: Text(r.name)),
                  ],
                  onChanged: (v) => setState(() => _roomId = v),
                  validator: (v) => v == null ? '請選擇房間' : null,
                ),
                TextFormField(
                  controller: _type,
                  decoration: const InputDecoration(
                    labelText: '種類',
                    helperText: '例如 air_conditioner、washer、kettle',
                  ),
                  validator: requiredText,
                ),
                DropdownButtonFormField<DeviceClass>(
                  initialValue: _class,
                  decoration: const InputDecoration(labelText: '類別'),
                  items: [
                    for (final c in DeviceClass.values)
                      DropdownMenuItem(value: c, child: Text(c.label)),
                  ],
                  onChanged: (v) => setState(() => _class = v ?? _class),
                ),
                TextFormField(
                  controller: _levels,
                  decoration: const InputDecoration(
                    labelText: '各檔位功率（kW）',
                    helperText: '由低到高，用逗號分隔；只有一檔就填一個數字',
                  ),
                  validator: _validateLevels,
                ),
                DropdownButtonFormField<int>(
                  initialValue: _priority,
                  decoration: const InputDecoration(
                    labelText: '優先度',
                    helperText: '1–5，數字越大越晚被削減',
                  ),
                  items: [
                    for (var p = 1; p <= 5; p++)
                      DropdownMenuItem(value: p, child: Text('$p')),
                  ],
                  onChanged: (v) => setState(() => _priority = v ?? 3),
                ),
                // ---- 依類別顯示的欄位 ----
                if (_isTimed) ...[
                  TextFormField(
                    controller: _runMinutes,
                    decoration: const InputDecoration(labelText: '運轉時長（分鐘）'),
                    validator: _validateRunMinutes,
                  ),
                  SwitchListTile(
                    contentPadding: EdgeInsets.zero,
                    title: const Text('可以中斷'),
                    subtitle: const Text('容量不足時能否暫停後重新排隊'),
                    value: _interruptible,
                    onChanged: (v) => setState(() => _interruptible = v),
                  ),
                ],
                if (_isComfort) ...[
                  DropdownButtonFormField<ClimateMode>(
                    initialValue: _climate,
                    decoration: const InputDecoration(labelText: '冷暖'),
                    items: [
                      for (final m in ClimateMode.values)
                        DropdownMenuItem(value: m, child: Text(m.label)),
                    ],
                    onChanged: (v) => setState(() => _climate = v ?? _climate),
                  ),
                  TextFormField(
                    controller: _rates,
                    decoration: const InputDecoration(
                      labelText: '各檔位升降溫速率（°C／分鐘）',
                      helperText: '數量和檔位相同，例如 0.1, 0.2, 0.3',
                    ),
                    validator: _validateRates,
                  ),
                ],
                if (_error case final e?)
                  Padding(
                    padding: const EdgeInsets.only(top: 12),
                    child: Text(e, style: const TextStyle(color: Colors.red)),
                  ),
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
