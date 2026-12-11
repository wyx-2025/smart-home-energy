/// 按鈕送出請求後的提示：成功、被拒絕或錯誤都用畫面下方的 SnackBar 告訴使用者。
library;

import 'package:material_ui/material_ui.dart';

import '../api/api_error.dart';

/// 在畫面下方顯示一則提示；[error] 為 true 時用紅色。
void showMessage(BuildContext context, String text, {bool error = false}) {
  final messenger = ScaffoldMessenger.of(context);
  messenger.hideCurrentSnackBar();
  messenger.showSnackBar(
    SnackBar(
      content: Text(text),
      backgroundColor: error ? Colors.red.shade700 : null,
    ),
  );
}

/// 執行一個 API 呼叫；失敗時顯示後端的錯誤訊息並回傳 null。
///
/// 成功後畫面會由 WebSocket 推來的新狀態更新，這裡不必自己改資料。
Future<T?> runApi<T>(BuildContext context, Future<T> Function() call) async {
  try {
    return await call();
  } on ApiException catch (e) {
    if (context.mounted) showMessage(context, e.message, error: true);
    return null;
  }
}
