/// "HH:MM" 時間輸入框與檢查（和後端 HHMM 格式相同）。
library;

import 'package:material_ui/material_ui.dart';

final _hhmm = RegExp(r'^([01]\d|2[0-3]):[0-5]\d$');

/// 檢查時間格式；正確回傳 null，錯誤回傳訊息（給 TextFormField 的 validator 用）。
String? validateHhmm(String? value, {bool required = true}) {
  final text = value?.trim() ?? '';
  if (text.isEmpty) return required ? '請輸入時間' : null;
  return _hhmm.hasMatch(text) ? null : '格式是 HH:MM，例如 18:30';
}

/// 一個輸入 HH:MM 的文字框。
class TimeField extends StatelessWidget {
  const TimeField({
    super.key,
    required this.controller,
    required this.label,
    this.required = true,
    this.helper,
  });

  final TextEditingController controller;
  final String label;
  final bool required;
  final String? helper;

  @override
  Widget build(BuildContext context) {
    return TextFormField(
      controller: controller,
      decoration: InputDecoration(
        labelText: label,
        hintText: 'HH:MM',
        helperText: helper,
      ),
      validator: (v) => validateHhmm(v, required: required),
    );
  }
}
