/// 選擇「某個房間或出門」的下拉選單（住戶位置、作息共用）。
library;

import 'package:material_ui/material_ui.dart';

import '../../core/models/models.dart';

/// 下拉選單不能用 null 當值，所以「出門」用這個字串代表
const awayValue = '__away__';

class LocationDropdown extends StatelessWidget {
  const LocationDropdown({
    super.key,
    required this.rooms,
    required this.value,
    required this.onChanged,
    this.label,
  });

  final List<Room> rooms;

  /// 房間 id；null = 出門
  final String? value;
  final ValueChanged<String?> onChanged;
  final String? label;

  @override
  Widget build(BuildContext context) {
    return DropdownButtonFormField<String>(
      initialValue: value ?? awayValue,
      decoration: InputDecoration(labelText: label),
      items: [
        const DropdownMenuItem(value: awayValue, child: Text('出門')),
        for (final r in rooms)
          DropdownMenuItem(value: r.id, child: Text(r.name)),
      ],
      onChanged: (v) => onChanged(v == awayValue ? null : v),
    );
  }
}
