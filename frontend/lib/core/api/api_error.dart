/// 把後端的錯誤回應轉成一個看得懂的例外（對應後端 400 / 404 / 422）。
library;

import 'dart:convert';

/// 呼叫後端失敗時丟出的例外，[message] 可以直接顯示給使用者。
class ApiException implements Exception {
  const ApiException(this.statusCode, this.message);

  /// HTTP 狀態碼；0 表示根本連不上後端
  final int statusCode;
  final String message;

  /// 找不到（例如房間已被刪除）
  bool get isNotFound => statusCode == 404;

  /// 連不上後端（沒啟動、網址錯誤）
  bool get isNetwork => statusCode == 0;

  /// 從錯誤回應的 body 取出訊息。
  ///
  /// - 400 / 404：`{"detail": "目標溫度必須介於 16–30 °C"}` → 直接用
  /// - 422（格式錯誤）：`{"detail": [{"loc": [...], "msg": "..."}]}` → 把每筆 msg 串起來
  factory ApiException.fromResponse(int statusCode, String body) {
    String message;
    try {
      final detail = (jsonDecode(body) as Map<String, dynamic>)['detail'];
      if (detail is String) {
        message = detail;
      } else if (detail is List) {
        message = detail
            .map((e) => '${(e['loc'] as List).last}: ${e['msg']}')
            .join('；');
      } else {
        message = body;
      }
    } on FormatException {
      message = body.isEmpty ? 'HTTP $statusCode' : body;
    }
    return ApiException(statusCode, message);
  }

  @override
  String toString() => 'ApiException($statusCode): $message';
}
