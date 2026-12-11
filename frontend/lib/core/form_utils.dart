/// 表單共用：產生 id、解析數字、欄位檢查。前端只做基本檢查，其餘規則由後端判斷。
library;

/// 由名稱產生 id，例如 "Guest Room" → "guest_room"；和現有 id 重複時加上 _2、_3…
String makeId(String name, Iterable<String> existing) {
  var base = name
      .trim()
      .toLowerCase()
      .replaceAll(RegExp(r'[^a-z0-9]+'), '_')
      .replaceAll(RegExp(r'^_+|_+$'), '');
  if (base.isEmpty) base = 'item'; // 例如名稱全是中文
  final taken = existing.toSet();
  var id = base;
  for (var n = 2; taken.contains(id); n++) {
    id = '${base}_$n';
  }
  return id;
}

/// "0.8, 1.4, 2" → [0.8, 1.4, 2.0]；有任何一項不是數字就回傳 null。
List<double>? parseNumberList(String text) {
  final parts = text
      .split(RegExp(r'[,，\s]+'))
      .where((p) => p.isNotEmpty)
      .toList();
  if (parts.isEmpty) return null;
  final numbers = parts.map(double.tryParse).toList();
  return numbers.contains(null) ? null : numbers.cast<double>();
}

/// [0.8, 1.4, 2.0] → "0.8, 1.4, 2"（編輯既有資料時填進文字框）
String formatNumberList(List<double> values) =>
    values.map(formatNumber).join(', ');

/// 2.0 → "2"、0.02 → "0.02"
String formatNumber(double v) =>
    v == v.roundToDouble() ? v.toStringAsFixed(0) : v.toString();

/// 必填文字
String? requiredText(String? value) =>
    (value == null || value.trim().isEmpty) ? '必填' : null;

/// 數字，並檢查範圍（[min]、[max] 都包含在內；null 表示不檢查）
String? numberInRange(String? value, {double? min, double? max}) {
  final v = double.tryParse(value?.trim() ?? '');
  if (v == null) return '請輸入數字';
  if (min != null && v < min) return '不能小於 ${formatNumber(min)}';
  if (max != null && v > max) return '不能大於 ${formatNumber(max)}';
  return null;
}
