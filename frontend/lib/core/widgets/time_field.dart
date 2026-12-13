/// "HH:MM" 時間輸入框與檢查（和後端 HHMM 格式相同）。
library;

import 'package:material_ui/material_ui.dart';

final _time = RegExp(r'^(\d{1,2}):(\d{2})$');

/// 把輸入整理成後端要的 "HH:MM"，例如 "8:10" → "08:10"；格式不對回傳 null。
String? normalizeHhmm(String? value) {
  final match = _time.firstMatch(value?.trim() ?? '');
  if (match == null) return null;
  final h = int.parse(match.group(1)!);
  final m = int.parse(match.group(2)!);
  if (h > 23 || m > 59) return null;
  return '${h.toString().padLeft(2, '0')}:${match.group(2)}';
}

/// 檢查時間格式；正確回傳 null，錯誤回傳訊息（給 TextFormField 的 validator 用）。
String? validateHhmm(String? value, {bool required = true}) {
  final text = value?.trim() ?? '';
  if (text.isEmpty) return required ? '請輸入時間' : null;
  return normalizeHhmm(text) == null ? '格式是 HH:MM，例如 18:30' : null;
}

/// 一個輸入 HH:MM 的文字框。
class TimeField extends StatelessWidget {
  const TimeField({
    super.key,
    required this.controller,
    required this.label,
    this.required = true,
    this.helper,
    this.extraCheck,
  });

  final TextEditingController controller;
  final String label;
  final bool required;
  final String? helper;

  /// 格式正確之後的額外檢查（收到整理好的 "HH:MM"），有問題回傳錯誤訊息
  final String? Function(String hhmm)? extraCheck;

  @override
  Widget build(BuildContext context) {
    return TextFormField(
      controller: controller,
      decoration: InputDecoration(
        labelText: label,
        hintText: 'HH:MM',
        helperText: helper,
        errorMaxLines: 2,
      ),
      validator: (v) {
        final error = validateHhmm(v, required: required);
        final hhmm = normalizeHhmm(v);
        if (error != null || hhmm == null || extraCheck == null) return error;
        return extraCheck!(hhmm);
      },
    );
  }
}
