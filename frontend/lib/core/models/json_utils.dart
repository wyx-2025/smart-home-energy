/// 解析 JSON 時共用的小工具。
///
/// JSON 的數字在 Dart 可能是 int（例如 6）也可能是 double（例如 6.5），
/// 統一用 num 接再轉成需要的型別，避免「int is not a subtype of double」錯誤。
library;

/// 後端傳來的一個 JSON 物件。
typedef Json = Map<String, dynamic>;

/// 數字 → double。
double toDouble(Object? value) => (value as num).toDouble();

/// 可能是 null 的數字 → double?。
double? toDoubleOrNull(Object? value) => (value as num?)?.toDouble();

/// 數字陣列 → `List<double>`。
List<double> toDoubleList(Object? value) =>
    (value as List).map(toDouble).toList(growable: false);

/// 物件陣列 → 用 fromJson 逐一轉成類別。
List<T> parseList<T>(Object? value, T Function(Json json) fromJson) =>
    (value as List)
        .map((item) => fromJson(item as Json))
        .toList(growable: false);
